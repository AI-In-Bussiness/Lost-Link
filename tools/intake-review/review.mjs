// Loopback preview only. The two detector scenarios use the same procedurally
// drawn image. No selected file leaves this tab and no write is supported.
import { staffView } from "/src/interface/staff.ts";
import { createHttpApi } from "/src/interface/http.ts";
import { draftFromDetections, INPUT_SIZE, OUTPUT_LENGTH } from "/src/lib/photos/item-draft.ts";

const response = await fetch("/intake-review/container.png");
const fixture = new Uint8Array(await response.arrayBuffer());
const bitmap = await createImageBitmap(new Blob([fixture], { type: "image/png" }));
const canvas = document.createElement("canvas");
canvas.width = bitmap.width;
canvas.height = bitmap.height;
const ctx = canvas.getContext("2d");
ctx.drawImage(bitmap, 0, 0);
bitmap.close();
const rgba = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
const rgb = new Uint8Array(canvas.width * canvas.height * 3);
for (let i = 0; i < rgb.length / 3; i++) {
  rgb.set(rgba.subarray(i * 4, i * 4 + 3), i * 3);
}

function addBox(predictions, classId, cx, cy, width, height, confidence) {
  const stride = 8;
  const x = Math.floor(cx / stride);
  const y = Math.floor(cy / stride);
  const offset = (y * (INPUT_SIZE / stride) + x) * 85;
  predictions.set([cx / stride - x, cy / stride - y,
    Math.log(width / stride), Math.log(height / stride), 1], offset);
  predictions[offset + 5 + classId] = confidence;
}

const slug = "fixture";
const api = createHttpApi([slug], async (path, options) => {
  const items = "/api/v1/organizations/fixture/staff/items";
  if (options.method === "GET" && path.split("?")[0] === items) {
    return Response.json({ data: [], page: { nextCursor: null } });
  }
  if (path === items + "/identify") {
    const bytes = new Uint8Array(await options.body.get("file").arrayBuffer());
    const predictions = new Float32Array(OUTPUT_LENGTH);
    if (bytes.length === fixture.length && bytes.every((v, i) => v === fixture[i])) {
      addBox(predictions, 41, 46, 71, 61, 77, 0.97);
      if (document.querySelector("#detections").value === "both") {
        addBox(predictions, 39, 173, 195, 147, 300, 0.69);
      }
    }
    const draft = draftFromDetections(predictions, { data: rgb, width: canvas.width, height: canvas.height });
    return draft ? Response.json({ data: draft }) :
      Response.json({ error: { code: "ITEM_NOT_RECOGNIZED" } }, { status: 422 });
  }
  return Response.json({ error: { code: "FORBIDDEN" } }, { status: 403 });
});

const view = await staffView({
  orgSlug: slug, orgName: "Fixture workspace", api,
  session: { name: "Fixture staff", email: "staff@example.invalid", staffOrgSlugs: [slug] },
  url: new URL("/o/fixture/staff/items/new", location.origin),
});
const root = document.querySelector("main");
root.innerHTML = view.html;
view.bind(root);
