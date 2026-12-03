import assert from "node:assert/strict";
import test from "node:test";
import { draftFromDetections, INPUT_SIZE, modelPixels, OUTPUT_LENGTH } from "../src/lib/photos/item-draft";

const plane = INPUT_SIZE * INPUT_SIZE;

function detection(predictions: Float32Array, column: number, row: number, classId: number, probability: number) {
  const offset = (row * (INPUT_SIZE / 8) + column) * 85;
  predictions.set([0, 0, Math.log(5), Math.log(5), 0.9], offset);
  predictions[offset + 5 + classId] = probability;
}

test("the model receives planar BGR pixels with 114 padding", () => {
  const input = modelPixels({ data: new Uint8Array([28, 60, 123, 91, 48, 3]), width: 2, height: 1 });
  assert.equal(input.length, plane * 3);
  assert.deepEqual([...input.slice(0, 3)], [123, 3, 114]);
  assert.deepEqual([...input.slice(plane, plane + 3)], [60, 48, 114]);
  assert.deepEqual([...input.slice(2 * plane, 2 * plane + 3)], [28, 91, 114]);
  assert.equal(input[INPUT_SIZE], 114);
});

test("a supported detection uses the item's color rather than the photo background", () => {
  const predictions = new Float32Array(OUTPUT_LENGTH);
  detection(predictions, 3, 3, 0, 0.99); // Person is excluded from inventory.
  detection(predictions, 5, 5, 39, 0.82);
  const width = 80;
  const height = 80;
  const data = new Uint8Array(width * height * 3).fill(255);
  for (let y = 20; y < 60; y++) {
    for (let x = 20; x < 60; x++) data.set([35, 82, 199], (y * width + x) * 3);
  }
  assert.deepEqual(draftFromDetections(predictions, { data, width, height }), {
    title: "Blue bottle",
    category: "bottle",
    color: "blue",
    publicDescription: "A blue bottle shown in the photo.",
  });
});

test("unsupported, low-confidence and padding-only detections allow manual intake", () => {
  const predictions = new Float32Array(OUTPUT_LENGTH);
  detection(predictions, 5, 5, 16, 0.95); // Dog is excluded from inventory.
  detection(predictions, 6, 6, 39, 0.2);
  detection(predictions, 20, 20, 39, 0.92);
  const width = 80;
  const height = 80;
  const data = new Uint8Array(width * height * 3);
  assert.equal(draftFromDetections(predictions, { data, width, height }), null);
});

function scene(width: number, height: number) {
  const predictions = new Float32Array(OUTPUT_LENGTH);
  const data = new Uint8Array(width * height * 3).fill(128);
  function box(id: number, confidence: number, cx: number, cy: number, w: number, h: number) {
    const x = Math.floor(cx / 8);
    const y = Math.floor(cy / 8);
    const offset = (y * (INPUT_SIZE / 8) + x) * 85;
    predictions.set([cx / 8 - x, cy / 8 - y, Math.log(w / 8), Math.log(h / 8), 1], offset);
    predictions[offset + 5 + id] = confidence;
  }
  return { box, data, predictions, draft: () => draftFromDetections(predictions, { data, width, height }) };
}

test("a larger foreground container beats a higher-confidence cup in a portrait photo", () => {
  const s = scene(240, 400);
  s.box(41, 0.98, 58, 100, 104, 130);
  s.box(39, 0.62, 135, 222, 148, 267);
  for (let y = 35; y < 165; y++) {
    for (let x = 6; x < 110; x++) s.data.set([238, 142, 43], (y * 240 + x) * 3);
  }
  assert.deepEqual(s.draft(), {
    title: "Gray bottle", publicDescription: "A gray bottle shown in the photo.",
    category: "bottle", color: "gray",
  });
});

test("a small background glass alone leaves the draft blank in a landscape photo", () => {
  const s = scene(400, 240);
  s.box(41, 0.99, 46, 36, 85, 72);
  assert.equal(s.draft(), null);
});

test("abstain when an unsupported object is the foreground subject", () => {
  const s = scene(240, 400);
  s.box(41, 0.96, 58, 100, 104, 130);
  s.box(16, 0.82, 132, 221, 145, 260);
  assert.equal(s.draft(), null);
});

test("two similarly prominent items abstain even when both have the same label", () => {
  for (const other of [39, 41]) {
    const s = scene(320, 240);
    s.box(39, 0.80, 90, 125, 105, 180);
    s.box(other, 0.83, 226, 125, 105, 180);
    assert.equal(s.draft(), null);
  }
});

test("overlapping anchors for the same bottle are one subject, conflicting labels are ambiguous", () => {
  for (const other of [39, 41]) {
    const s = scene(240, 320);
    s.box(39, 0.79, 120, 155, 88, 210);
    s.box(other, 0.78, 128, 159, 87, 211);
    assert.equal(s.draft()?.title ?? null, other === 39 ? "Gray bottle" : null);
  }
});

test("a clear subject without a dominant color still has a title without a guessed color", () => {
  const s = scene(240, 240);
  s.box(39, 0.9, 120, 120, 100, 180);
  for (let y = 0; y < 120; y++) {
    s.data.fill(0, (y * 240) * 3, ((y + 1) * 240) * 3);
  }
  assert.deepEqual(s.draft(), {
    title: "Bottle", publicDescription: "A bottle shown in the photo.", category: "bottle", color: "unknown",
  });
});

test("a foreground box with two near-tied class probabilities abstains", () => {
  const s = scene(240, 240);
  s.box(39, 0.80, 120, 120, 100, 180);
  const row = (15 * (INPUT_SIZE / 8) + 15) * 85;
  s.predictions[row + 5 + 41] = 0.78;
  assert.equal(s.draft(), null);
});
