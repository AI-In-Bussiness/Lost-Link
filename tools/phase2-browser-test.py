"""Phase 2 behavioral checks. Start `node tools/phase2-preview.mjs` first.

Requires Python Playwright and a Chromium executable (CHROMIUM_PATH optional).
Fictional evidence only; generated screenshots go to /tmp, never source control.
"""
import os
import struct
import unittest
import zlib
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get('LOSTLINK_PREVIEW_URL', 'http://127.0.0.1:4173')
SCHOOL = '/o/cedar-grove'


def png_bytes(red=160):
    """Original, tiny raster fixture; no external assets or image library needed."""
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    pixels = b''.join(b'\0' + bytes([red, 80, 120, 255]) * 4 for _ in range(4))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', 4, 4, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b''))


class InterfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = sync_playwright().start()
        chromium = os.environ.get('CHROMIUM_PATH')
        if not chromium and Path('/usr/bin/chromium').exists():
            chromium = '/usr/bin/chromium'
        if os.environ.get('LOSTLINK_TEST_BROWSER') == 'webkit':
            cls.browser = cls.runtime.webkit.launch(headless=True)
        else:
            cls.browser = cls.runtime.chromium.launch(
                **({'executable_path': chromium} if chromium else {}),
                headless=True, args=['--no-sandbox'])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.runtime.stop()

    def setUp(self):
        self.context = self.browser.new_context(viewport={'width': 1440, 'height': 1000})
        self.page = self.context.new_page()
        self.errors = []
        self.page.on('pageerror', lambda err: self.errors.append(str(err)))
        self.page.goto(BASE)
        self.ready()

    def tearDown(self):
        self.context.close()
        self.assertEqual(self.errors, [], 'Uncaught browser errors')

    def ready(self):
        self.page.locator('form[aria-busy="true"]').wait_for(state='hidden')
        self.page.locator('main:not([aria-busy])').wait_for()

    def route(self, path):
        self.page.evaluate("path => {history.pushState({}, '', path); dispatchEvent(new PopStateEvent('popstate'));}", path)
        self.ready()

    def control(self, kind, value):
        self.page.locator('.demo-panel details').evaluate('node => node.open = true')
        self.page.locator('#demo-' + kind).select_option(value)
        self.ready()

    def tab_to(self, target):
        """Find a control with native Tab navigation; never programmatically focus it."""
        expect(target).to_be_visible()
        for _ in range(100):
            if target.evaluate('node => node === document.activeElement'):
                return
            self.page.keyboard.press('Tab')
        self.fail('Control was not reachable using the Tab key: ' + str(target))

    def keyboard_activate(self, target, key='Enter'):
        self.tab_to(target)
        self.page.keyboard.press(key)

    def test_landing_features_and_next_steps(self):
        p = self.page
        expect(p.locator('.hero-description')).to_contain_text('Your school’s lost-and-found')
        expect(p.locator('.feature-notes')).to_contain_text('Keep your proof private')
        expect(p.locator('.feature-notes')).to_contain_text('physical handover')
        self.keyboard_activate(p.get_by_role('link', name='Explore features', exact=True))
        expect(p.locator('#features')).to_be_focused()
        self.assertTrue(p.url.endswith('#features'))
        self.keyboard_activate(p.get_by_role('link', name='How it works', exact=True))
        expect(p.locator('#how-it-works')).to_be_focused()
        self.assertTrue(p.url.endswith('#how-it-works'))
        p.go_back()
        self.ready()
        expect(p.locator('#features')).to_be_focused()
        p.reload()
        self.ready()
        expect(p.locator('#features')).to_be_focused()
        p.get_by_role('link', name='Create an account', exact=True).click()
        self.ready()
        expect(p.get_by_role('button', name='Continue as demo student')).to_be_visible()
        p.get_by_role('button', name='Continue as demo student').click()
        self.ready()
        self.route('/')
        p.get_by_role('link', name='View my claims', exact=True).click()
        self.ready()
        self.assertEqual(p.url, BASE + '/my/claims')
        self.route('/')
        p.get_by_role('link', name='Staff sign in', exact=True).click()
        self.ready()
        expect(p.get_by_role('button', name='Continue as demo staff')).to_be_visible()

    def test_decorative_motion_controls_and_keyboard_visibility(self):
        p = self.page
        expect(p.locator('html')).to_have_attribute('data-motion', 'active')
        expect(p.get_by_role('button', name='Pause animations', exact=True)).to_have_attribute('aria-pressed', 'false')
        # Decorative loops stop outside the viewport and resume at the same scene.
        p.locator('.paper-scene').scroll_into_view_if_needed()
        p.wait_for_function("() => document.querySelector('.paper-scene').classList.contains('is-in-view')")
        expect(p.locator('.scene-paper')).to_have_css('animation-play-state', 'running')
        p.locator('.site-footer').scroll_into_view_if_needed()
        p.wait_for_function("() => !document.querySelector('.paper-scene').classList.contains('is-in-view')")
        expect(p.locator('.scene-paper')).to_have_css('animation-play-state', 'paused')
        expect(p.locator('.draw-line')).to_have_css('animation-play-state', 'paused')
        p.locator('.paper-scene').scroll_into_view_if_needed()
        p.wait_for_function("() => document.querySelector('.paper-scene').classList.contains('is-in-view')")
        expect(p.locator('.scene-paper')).to_have_css('animation-play-state', 'running')
        # Keyboard anchor navigation immediately reveals and focuses its target.
        self.keyboard_activate(p.get_by_role('link', name='Find my stuff', exact=True))
        expect(p.locator('#find-item')).to_be_focused()
        expect(p.locator('#find-item')).to_have_css('opacity', '1')
        self.keyboard_activate(p.get_by_role('button', name='Pause animations', exact=True))
        expect(p.locator('html')).to_have_attribute('data-motion', 'paused')
        expect(p.get_by_role('button', name='Resume animations', exact=True)).to_have_attribute('aria-pressed', 'true')
        self.assertTrue(p.locator('[data-reveal]').evaluate_all("nodes => nodes.every(n => getComputedStyle(n).opacity === '1')"))
        self.assertTrue(p.locator('.paper-object').evaluate_all("nodes => nodes.every(n => getComputedStyle(n).animationPlayState === 'paused' || getComputedStyle(n).animationName === 'none')"))
        p.get_by_role('link', name='Find an item', exact=True).click()
        self.ready()
        expect(p.locator('html')).to_have_attribute('data-motion', 'paused')
        # A manually paused page stays quiet after a full document reload.
        p.reload()
        self.ready()
        expect(p.locator('html')).to_have_attribute('data-motion', 'paused')
        expect(p.get_by_role('button', name='Resume animations', exact=True)).to_have_attribute('aria-pressed', 'true')
        self.route('/')
        self.assertTrue(p.locator('[data-reveal]').evaluate_all("nodes => nodes.every(n => getComputedStyle(n).opacity === '1')"))
        self.assertTrue(p.locator('.paper-object').evaluate_all("nodes => nodes.every(n => getComputedStyle(n).animationPlayState === 'paused' || getComputedStyle(n).animationName === 'none')"))
        self.keyboard_activate(p.get_by_role('button', name='Resume animations', exact=True))
        expect(p.locator('html')).to_have_attribute('data-motion', 'active')
        self.route('/')
        # OS preference changes apply immediately and do not erase a manual pause.
        p.get_by_role('button', name='Pause animations', exact=True).click()
        p.emulate_media(reduced_motion='reduce')
        expect(p.get_by_role('button', name='Motion reduced', exact=True)).to_be_disabled()
        expect(p.locator('html')).to_have_attribute('data-motion', 'paused')
        self.assertTrue(p.locator('.paper-object').evaluate_all("nodes => nodes.every(n => getComputedStyle(n).animationName === 'none')"))
        p.emulate_media(reduced_motion='no-preference')
        expect(p.get_by_role('button', name='Resume animations', exact=True)).to_be_enabled()
        expect(p.locator('html')).to_have_attribute('data-motion', 'paused')
        p.get_by_role('button', name='Resume animations', exact=True).click()
        expect(p.locator('html')).to_have_attribute('data-motion', 'active')
        p.emulate_media(reduced_motion='reduce')
        expect(p.locator('html')).to_have_attribute('data-motion', 'paused')
        expect(p.get_by_role('button', name='Motion reduced', exact=True)).to_be_disabled()
        p.emulate_media(reduced_motion='no-preference')
        expect(p.locator('html')).to_have_attribute('data-motion', 'active')
        self.assertEqual(p.evaluate('localStorage.length + sessionStorage.length'), 0)

    def test_decorative_art_does_not_escape_or_cover_search_controls(self):
        p = self.page
        for reduced in [False, True]:
            p.emulate_media(reduced_motion='reduce' if reduced else 'no-preference')
            for width in [320, 390, 667, 760, 768, 1024, 1440]:
                with self.subTest(width=width, reduced_motion=reduced):
                    p.set_viewport_size({'width': width, 'height': 1000})
                    self.route('/')
                    p.evaluate('async () => {await document.fonts.ready}')
                    # Sample float extremes and lateral shifts, including transition
                    # endpoints. A bounded parent alone does not prove its art fits.
                    for phase in [0, 0.5, 1]:
                        for tilt in ['left', 'center', 'right']:
                            measured = p.locator('.paper-scene').evaluate("""(scene, sample) => {
                              scene.dataset.tilt = sample.tilt;
                              for (const animation of scene.getAnimations({subtree:true})) {
                                const duration = animation.effect.getTiming().duration;
                                animation.pause();
                                if (typeof duration === 'number')
                                  animation.currentTime = duration * (animation instanceof CSSTransition ? 1 : sample.phase);
                              }
                              const objects = [...scene.querySelectorAll('.paper-object')].map(node => {
                                const box = node.getBoundingClientRect();
                                return {name:node.className, left:box.left, right:box.right, top:box.top, bottom:box.bottom};
                              });
                              const icons = [...scene.querySelectorAll('.arrow-icon')].map(node => {
                                const box = node.getBoundingClientRect();
                                return {width:box.width, height:box.height};
                              });
                              const front=scene.querySelector('.pencil-front');
                              const wood=scene.querySelector('.pencil-wood');
                              const heading=scene.querySelector(':scope > .art-heading').getBoundingClientRect();
                              const caption=scene.querySelector(':scope > figcaption').getBoundingClientRect();
                              return {objects, icons, width:innerWidth,
                                clearance:objects.map(box=>({name:box.name,top:box.top-heading.bottom,bottom:caption.top-box.bottom})),
                                pencilSeam:wood.offsetTop-(front.offsetTop+front.offsetHeight),
                                scrollWidth:document.documentElement.scrollWidth};
                            }""", {'phase':phase, 'tilt':tilt})
                            self.assertLessEqual(measured['scrollWidth'], width, measured)
                            # All three moving objects leave the heading and caption
                            # readable throughout the float, including reduced motion.
                            for clearance in measured['clearance']:
                                self.assertGreaterEqual(min(clearance['top'], clearance['bottom']), -1, measured)
                            # The barrel and wooden tip meet without coplanar overlap.
                            self.assertGreaterEqual(measured['pencilSeam'], 0, measured)
                            for artwork in measured['objects']:
                                self.assertGreaterEqual(artwork['left'], -1, measured)
                                self.assertLessEqual(artwork['right'], width + 1, measured)
                            # A small sheet icon must not inherit the large sketch's
                            # canvas dimensions and displace its caption.
                            for icon in measured['icons']:
                                self.assertLessEqual(max(icon.values()), 40, measured)
                    for target in p.locator('.hero-actions a, #home-school, #home-query, #home-search button').all():
                        target.scroll_into_view_if_needed()
                        hit = target.evaluate("""node => {
                          const box=node.getBoundingClientRect();
                          const top=document.elementFromPoint(box.left+box.width/2,box.top+box.height/2);
                          return {name:node.id||node.textContent.trim(),reachable:top!==null&&node.contains(top)};
                        }""")
                        self.assertTrue(hit['reachable'], hit)

    def test_staff_tables_keep_words_readable_and_actions_reachable(self):
        p = self.page
        self.control('persona', 'staff')
        for width in [320, 390, 768]:
            p.set_viewport_size({'width': width, 'height': 1000})
            for reduced in [False, True]:
                p.emulate_media(reduced_motion='reduce' if reduced else 'no-preference')
                for path, action in [(SCHOOL + '/staff?status=all', 'Review'), (SCHOOL + '/staff/items', 'Manage')]:
                    with self.subTest(width=width, route=path, reduced_motion=reduced):
                        self.route(path)
                        region = p.get_by_role('region', name='Claim review table' if action == 'Review' else 'Found-item inventory table', exact=True)
                        # Normal words must not become vertical columns of glyphs.
                        wrapping = region.locator('th, td a, td .badge').evaluate_all(r"""nodes => nodes.map(node => {
                          const text = [...node.childNodes].find(child => child.nodeType === Node.TEXT_NODE && child.textContent.trim());
                          if (!text) return null;
                          const start = text.textContent.search(/\S/), word = text.textContent.trim().split(/\s/)[0];
                          const range = document.createRange();
                          range.setStart(text,start);range.setEnd(text,start+word.length);
                          return {word,lines:range.getClientRects().length};
                        }).filter(Boolean)""")
                        for word in wrapping:
                            self.assertEqual(word['lines'], 1, wrapping)
                        self.assertFalse(p.evaluate('document.documentElement.scrollWidth > innerWidth'))
                        region.scroll_into_view_if_needed()
                        region.focus()
                        can_scroll = region.evaluate('node => node.scrollWidth > node.clientWidth')
                        if can_scroll:
                            p.keyboard.press('ArrowRight')
                            p.wait_for_function("label => document.querySelector('[aria-label=\"' + label + '\"]').scrollLeft > 0", arg=region.get_attribute('aria-label'))
                        link = region.get_by_role('link', name=action + ' ', exact=False).first
                        expected = link.get_attribute('href')
                        self.keyboard_activate(link)
                        self.ready()
                        self.assertEqual(p.url, BASE + expected)

    def test_landing_stays_available_without_school_directory(self):
        p = self.page
        # Exercise the live composition contract with a synthetic directory only.
        p.evaluate("""async () => {
          const {mountLostLink} = await import('/src/interface/app.ts');
          const {createMockApi,createMockStore} = await import('/src/mocks/client.ts');
          const original = createMockApi(createMockStore());
          window.__homeDirectory = 'failure';
          const api = {...original,live:true,listOrganizations:async () =>
            window.__homeDirectory === 'failure'
              ? {ok:false,error:{code:'NETWORK_ERROR',message:'Unavailable',requestId:'test'}}
              : window.__homeDirectory === 'empty' ? {ok:true,data:[]} : original.listOrganizations()};
          document.querySelector('#app').remove();
          const root = document.createElement('div');root.id='app';document.body.prepend(root);
          window.__homeApp = mountLostLink(root,{live:true,getApi:()=>api,
            getSession:()=>null,signOut:()=>{}});
        }""")
        self.ready()
        expect(p.get_by_role('heading', level=1, name='LOST. FOUND.', exact=True)).to_be_visible()
        expect(p.locator('.hero-description')).to_contain_text('Your school’s lost-and-found')
        expect(p.locator('#features')).to_be_visible()
        expect(p.locator('main')).to_contain_text('We couldn’t load the school list.')
        expect(p.locator('#home-search')).to_have_count(0)
        expect(p.get_by_role('link', name='Create an account', exact=True)).to_have_attribute('href', '/sign-up')
        p.evaluate("window.__homeDirectory = 'normal'")
        p.get_by_role('button', name='Try again', exact=True).click()
        self.ready()
        expect(p.locator('#home-search')).to_be_visible()
        expect(p.locator('h1')).to_be_focused()
        p.evaluate("window.__homeDirectory = 'empty'; window.__homeApp.refresh()")
        self.ready()
        expect(p.locator('main')).to_contain_text('No schools are currently listing items.')
        expect(p.locator('#features')).to_be_visible()
        expect(p.locator('#home-search')).to_have_count(0)
        expect(p.get_by_role('button', name='Try again', exact=True)).to_have_count(0)

    def test_public_search_filters_and_private_boundary(self):
        p = self.page
        p.get_by_label('What are you looking for?').fill('black Nike duffel')
        p.get_by_label('What are you looking for?').press('Enter')
        self.ready()
        self.assertIn('q=black+Nike+duffel', p.url)
        expect(p.locator('.item-card').first).to_contain_text('Black Nike duffel bag')
        self.assertNotIn('item-maple', p.locator('main').inner_html())
        p.get_by_label('Category', exact=True).select_option('bag')
        p.get_by_label('Color', exact=True).select_option('black')
        p.get_by_label('Found on or after').fill('2026-10-23')
        p.get_by_label('Found on or before').fill('2026-10-25')
        p.get_by_role('button', name='Search items').click()
        self.ready()
        expect(p.locator('.item-card')).to_have_count(1)
        p.get_by_role('link', name='Black Nike duffel bag', exact=True).click()
        self.ready()
        expect(p.locator('h1')).to_have_text('Black Nike duffel bag')
        self.assertNotIn('purple jump rope', p.locator('main').inner_text())
        self.assertNotIn('cabinet', p.locator('main').inner_text().lower())
        p.get_by_role('link', name='This might be mine').click()
        self.ready()
        self.assertIn('/sign-in?returnTo=', p.url)
        p.get_by_role('button', name='Continue as demo student').click()
        self.ready()
        expect(p.locator('#claim-form')).to_be_visible()
        self.assertIn('/items/item-duffel/claim', p.url)

    @unittest.skipUnless(os.environ.get('AXE_SCRIPT'), 'Set AXE_SCRIPT to a local axe-core axe.min.js')
    def test_accessibility_scan(self):
        p = self.page
        axe = Path(os.environ['AXE_SCRIPT']).read_text()
        routes = [('/', 'anonymous'), (SCHOOL + '/search', 'anonymous'),
                  (SCHOOL + '/items/item-duffel', 'anonymous'), ('/sign-in', 'anonymous'),
                  (SCHOOL + '/items/item-duffel/claim', 'student'), ('/my/claims', 'student'),
                  ('/my/claims/claim-approved', 'student'),
                  (SCHOOL + '/staff', 'staff'), (SCHOOL + '/staff/items', 'staff'),
                  (SCHOOL + '/staff/items/new', 'staff'),
                  (SCHOOL + '/staff/items/item-jacket', 'staff'),
                  (SCHOOL + '/staff/claims/claim-pending', 'staff')]
        for path, persona in routes:
            self.control('persona', persona)
            self.route(path)
            p.evaluate(axe)
            violations = p.evaluate("""async () => (await axe.run(document, {runOnly:{type:'tag',
              values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v =>
              ({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target)}))""")
            self.assertEqual(violations, [], path)

    def test_claim_approve_physical_return_and_status(self):
        p = self.page
        self.control('persona', 'student')
        self.route(SCHOOL + '/items/item-duffel/claim')
        p.get_by_label('How can staff tell this belongs to you?').fill('mine')
        p.get_by_role('button', name='Send private claim').click()
        expect(p.locator('.error-summary')).to_be_focused()
        expect(p.get_by_label('How can staff tell this belongs to you?')).to_have_value('mine')
        evidence = 'The inside pocket contains a fictional purple jump rope.'
        p.get_by_label('How can staff tell this belongs to you?').fill(evidence)
        p.get_by_role('button', name='Send private claim').click()
        self.ready()
        expect(p.locator('main')).to_contain_text('Claim received. Staff will review your ownership details.')
        claim_id = p.url.split('/my/claims/')[1].split('?')[0]
        self.assertNotIn('jump', p.url)
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff/claims/' + claim_id)
        expect(p.locator('main')).to_contain_text(evidence)
        p.get_by_role('button', name='Approve for collection').click()
        self.ready()
        expect(p.locator('#return-form')).to_be_visible()
        expect(p.locator('.badge.approved')).to_be_visible()
        p.get_by_role('button', name='Mark item returned').click()
        expect(p.locator('.error-summary')).to_be_focused()
        p.locator('#handover').check()
        p.get_by_role('button', name='Mark item returned').click()
        self.ready()
        expect(p.locator('main')).to_contain_text('Item returned')
        self.control('persona', 'student')
        self.route('/my/claims/' + claim_id)
        expect(p.locator('.badge.fulfilled')).to_be_visible()
        self.route(SCHOOL + '/search?q=duffel')
        expect(p.locator('main')).to_contain_text('No matching items found.')
        self.route('/my/claims/claim-competing')
        expect(p.locator('h1')).to_have_text('This page is unavailable')

    def test_keyboard_only_search_claim_review_and_return(self):
        p = self.page
        self.tab_to(p.get_by_label('What are you looking for?'))
        p.keyboard.type('black Nike duffel')
        p.keyboard.press('Enter')
        self.ready()
        self.keyboard_activate(p.get_by_role('link', name='Black Nike duffel bag', exact=True))
        self.ready()
        self.keyboard_activate(p.get_by_role('link', name='This might be mine'))
        self.ready()
        self.keyboard_activate(p.get_by_role('button', name='Continue as demo student'))
        self.ready()
        self.tab_to(p.get_by_label('How can staff tell this belongs to you?'))
        p.keyboard.type('Fictional purple jump rope in the inside pocket.')
        self.keyboard_activate(p.get_by_role('button', name='Send private claim'))
        self.ready()
        claim_id = p.url.split('/my/claims/')[1].split('?')[0]
        # The persona control is review-harness setup, outside the product journey.
        self.control('persona', 'staff')
        self.keyboard_activate(p.locator('.main-nav').get_by_role('link', name='Staff workspace'))
        self.ready()
        self.keyboard_activate(p.locator(f'a[href="{SCHOOL}/staff/claims/{claim_id}"]'))
        self.ready()
        self.keyboard_activate(p.get_by_role('button', name='Approve for collection'))
        self.ready()
        self.keyboard_activate(p.locator('#handover'), key='Space')
        self.keyboard_activate(p.get_by_role('button', name='Mark item returned'))
        self.ready()
        expect(p.locator('main')).to_contain_text('Item returned')
        self.assertEqual(p.evaluate('localStorage.length + sessionStorage.length'), 0)

    def test_own_statuses_duplicate_receipt_and_empty_lists(self):
        p = self.page
        self.control('persona', 'student')
        for claim_id, status in [('claim-pending', 'pending'), ('claim-approved', 'approved'),
                                 ('claim-rejected', 'rejected')]:
            self.route('/my/claims/' + claim_id)
            expect(p.locator('.badge.' + status)).to_be_visible()
            if status == 'approved':
                expect(p.locator('main')).to_contain_text('Collection instructions')
            else:
                self.assertEqual(p.get_by_role('heading', name='Collection instructions').count(), 0)
        self.control('persona', 'otherStudent')
        self.route('/my/claims/claim-fulfilled')
        expect(p.locator('.badge.fulfilled')).to_be_visible()
        self.control('persona', 'student')
        for _ in range(2):
            self.route(SCHOOL + '/items/item-duffel/claim')
            p.get_by_label('How can staff tell this belongs to you?').fill('Fictional purple jump rope in the inside pocket.')
            p.get_by_role('button', name='Send private claim').click()
            self.ready()
            current = p.url.split('/my/claims/')[1].split('?')[0]
            if _ == 0:
                first_receipt = current
            else:
                self.assertEqual(current, first_receipt)
        self.control('scenario', 'empty')
        self.route('/my/claims')
        expect(p.locator('main')).to_contain_text('No claims yet')
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff')
        expect(p.locator('main')).to_contain_text('No pending claims here.')
        self.route(SCHOOL + '/staff/items')
        expect(p.locator('main')).to_contain_text('No items in this view.')

    def test_history_and_cross_school_sign_in_context(self):
        p = self.page
        p.get_by_label('Your school', exact=True).select_option('maple-hill')
        p.get_by_label('What are you looking for?').fill('duffel')
        p.get_by_role('button', name='Find my item').click()
        self.ready()
        search_url = p.url
        p.get_by_role('link', name='Black Nike duffel bag', exact=True).click()
        self.ready()
        item_url = p.url
        p.go_back()
        self.ready()
        self.assertEqual(p.url, search_url)
        expect(p.get_by_label('Describe your item')).to_have_value('duffel')
        p.go_forward()
        self.ready()
        self.assertEqual(p.url, item_url)
        p.get_by_role('link', name='This might be mine').click()
        self.ready()
        expect(p.locator('#school-name')).to_have_text('Flint Hill School')
        expect(p.get_by_role('link', name='Back to school search')).to_have_attribute('href', '/o/maple-hill/search')
        p.get_by_role('button', name='Continue as demo student').click()
        self.ready()
        self.assertIn('/o/maple-hill/items/item-maple-duffel/claim', p.url)
        p.get_by_label('How can staff tell this belongs to you?').fill('Fictional Flint Hill ownership detail in the inner pocket.')
        p.get_by_role('button', name='Send private claim').click()
        self.ready()
        expect(p.locator('#school-name')).to_have_text('Flint Hill School')
        expect(p.locator('.main-nav').get_by_role('link', name='Find an item')).to_have_attribute('href', '/o/maple-hill/search')

    def test_staff_intake_public_preview_and_rejection(self):
        p = self.page
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff/items/new')
        for label, value in [
            ('Item title', 'Purple pencil case'),
            ('Public description', 'Purple zip pencil case with a fabric handle.'),
            ('Color', 'purple'), ('Broad found location', 'Art room'),
            ('Date found', '2026-10-25'),
            ('Identifying notes (optional)', 'Secret fictional star inside the lining.'),
            ('Staff storage location', 'Fictional cabinet C')]:
            p.get_by_label(label, exact=True).fill(value)
        p.get_by_label('Category', exact=True).select_option('accessory')
        p.get_by_role('button', name='Preview public listing').click()
        expect(p.locator('#public-preview')).to_be_visible()
        self.assertNotIn('Secret fictional', p.locator('#public-preview').inner_text())
        self.assertNotIn('cabinet C', p.locator('#public-preview').inner_text())
        p.get_by_role('button', name='Publish demo item').click()
        self.ready()
        item_id = p.url.rsplit('/', 1)[1]
        expect(p.locator('h1')).to_have_text('Purple pencil case')
        self.route(SCHOOL + '/staff/items?status=available')
        expect(p.locator('main')).to_contain_text('Purple pencil case')
        self.control('persona', 'anonymous')
        self.route(SCHOOL + '/items/' + item_id)
        self.assertNotIn('Secret fictional', p.locator('main').inner_text())
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff/claims/claim-pending')
        p.get_by_label('Reason for rejection').fill('The private identifying detail did not match.')
        p.get_by_role('button', name='Reject claim').click()
        self.ready()
        expect(p.locator('.badge.rejected')).to_be_visible()
        self.control('persona', 'student')
        self.route('/my/claims/claim-pending')
        expect(p.locator('main')).to_contain_text('The private identifying detail did not match.')

    def test_errors_empty_fallback_and_access(self):
        p = self.page
        self.route(SCHOOL + '/search?q=telescope')
        expect(p.locator('main')).to_contain_text('No matching items found.')
        self.control('scenario', 'network')
        expect(p.locator('h1')).to_have_text('We couldn’t load this page')
        self.assertIn('q=telescope', p.url)
        p.get_by_role('button', name='Try again', exact=True).click()
        self.ready()
        expect(p.locator('h1')).to_have_text('We couldn’t load this page')
        self.control('scenario', 'normal')
        expect(p.locator('#q')).to_have_value('telescope')
        self.control('scenario', 'rateLimit')
        expect(p.locator('main')).to_contain_text('Too many requests. Try again later.')
        self.control('scenario', 'normal')
        self.control('scenario', 'empty')
        self.route(SCHOOL + '/search')
        expect(p.locator('main')).to_contain_text('No items are listed here yet.')
        self.control('scenario', 'aiUnavailable')
        expect(p.locator('main')).to_contain_text('Showing keyword and filter results while smart matching is unavailable.')
        self.control('scenario', 'normal')
        self.control('persona', 'student')
        self.route(SCHOOL + '/staff')
        expect(p.locator('h1')).to_have_text('This page is unavailable')
        self.assertNotIn('Moon Club', p.locator('main').inner_text())
        self.assertNotIn('Staff workspace', p.locator('.main-nav').inner_text())
        self.control('persona', 'otherStaff')
        self.route(SCHOOL + '/staff/items/new')
        expect(p.locator('h1')).to_have_text('This page is unavailable')
        self.route('/o/closed-school/search')
        expect(p.locator('h1')).to_have_text('This page is unavailable')
        self.route('/sign-in?returnTo=https%3A%2F%2Fevil.invalid')
        p.get_by_role('button', name='Continue as demo student').click()
        self.ready()
        self.assertEqual(p.url, BASE + '/my/claims')

    def test_submission_failure_retains_evidence_and_retry(self):
        p = self.page
        # Exercise the public dependency-injection seam with a failing transport.
        p.evaluate("""async () => {
          const {claimsView} = await import('/src/interface/claims.ts');
          const {createMockApi,createMockStore} = await import('/src/mocks/client.ts');
          const api = createMockApi(createMockStore(), {persona:'student'});
          let attempts = 0;
          const transport = {...api, submitClaim: async input => ++attempts === 1
            ? {ok:false,error:{code:'INTERNAL_ERROR',message:'Please retry your claim.',requestId:'test'}}
            : api.submitClaim(input)};
          const ctx = {api:transport,url:new URL('/o/cedar-grove/items/item-duffel/claim',location.origin),
            orgSlug:'cedar-grove',orgName:'Fairfax High School',
            session:{name:'Avery',email:'avery@example.invalid',staffOrgSlugs:[]},
            navigate:path => window.__claimPath=path,refresh:()=>{}};
          const view = await claimsView(ctx);
          const section = document.createElement('section'); section.id='transport-test';
          document.querySelector('#app').hidden=true;
          section.innerHTML=view.html; document.body.append(section); view.bind(section);
        }""")
        evidence = 'Fictional purple jump rope in the inside pocket.'
        p.get_by_label('How can staff tell this belongs to you?').fill(evidence)
        p.get_by_role('button', name='Send private claim').click()
        expect(p.locator('.error-summary')).to_be_focused()
        expect(p.get_by_label('How can staff tell this belongs to you?')).to_have_value(evidence)
        p.get_by_role('button', name='Send private claim').click()
        p.wait_for_function("() => window.__claimPath?.startsWith('/my/claims/')")
        self.assertEqual(p.evaluate('localStorage.length + sessionStorage.length'), 0)

    def test_conflict_recovery_preserves_forms_and_error_links_focus(self):
        p = self.page
        p.evaluate("""async () => {
          const {claimsView} = await import('/src/interface/claims.ts');
          const {createMockApi,createMockStore} = await import('/src/mocks/client.ts');
          const api = createMockApi(createMockStore(), {persona:'student'});
          const conflict={ok:false,error:{code:'CONFLICT',message:'This item is no longer available.',requestId:'test'}};
          const ctx={api:{...api,submitClaim:async()=>conflict},
            url:new URL('/o/cedar-grove/items/item-duffel/claim',location.origin),
            orgSlug:'cedar-grove',orgName:'Fairfax High School',
            session:{name:'Avery',email:'avery@example.invalid',staffOrgSlugs:[]},navigate:()=>{},refresh:()=>{}};
          const view=await claimsView(ctx);
          const section=document.createElement('section');section.id='conflict-test';
          document.querySelector('#app').hidden=true;section.innerHTML=view.html;
          document.body.append(section);view.bind(section);
        }""")
        evidence = 'Fictional purple jump rope in the inside pocket.'
        p.get_by_label('How can staff tell this belongs to you?').fill(evidence)
        p.get_by_role('button', name='Send private claim').click()
        expect(p.locator('.error-summary')).to_be_focused()
        expect(p.get_by_label('How can staff tell this belongs to you?')).to_have_value(evidence)
        expect(p.get_by_role('link', name='Refresh item availability')).to_have_attribute('href', SCHOOL + '/items/item-duffel')
        p.evaluate("""async () => {
          document.querySelector('#conflict-test').remove();
          const {staffView}=await import('/src/interface/staff.ts');
          const {createMockApi,createMockStore}=await import('/src/mocks/client.ts');
          const api=createMockApi(createMockStore(),{persona:'staff'});
          const conflict={ok:false,error:{code:'CONFLICT',message:'Another staff member reviewed this claim.',requestId:'test'}};
          const ctx={api:{...api,decideClaim:async()=>conflict},
            url:new URL('/o/cedar-grove/staff/claims/claim-pending',location.origin),
            orgSlug:'cedar-grove',orgName:'Fairfax High School',
            session:{name:'Staff',email:'staff@example.invalid',staffOrgSlugs:['cedar-grove']},
            navigate:()=>{},refresh:()=>window.__refreshed=true};
          const view=await staffView(ctx);
          const section=document.createElement('section');section.id='conflict-test';section.innerHTML=view.html;
          document.body.append(section);view.bind(section);
        }""")
        reason = 'The fictional identifying detail did not match.'
        p.get_by_label('Reason for rejection').fill(reason)
        p.get_by_role('button', name='Reject claim').click()
        expect(p.locator('.error-summary')).to_be_focused()
        expect(p.get_by_label('Reason for rejection')).to_have_value(reason)
        expect(p.locator('.badge.pending')).to_be_visible()
        p.get_by_role('button', name='Refresh current status').click()
        self.assertTrue(p.evaluate('window.__refreshed'))
        p.evaluate("document.querySelector('#conflict-test').remove(); document.querySelector('#app').hidden=false")
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff/items/new')
        p.get_by_label('Image description').fill('')
        p.get_by_role('button', name='Preview public listing').click()
        p.locator('.error-summary a[href="#photo.alt"]').click()
        expect(p.get_by_label('Image description')).to_be_focused()

    def test_local_photo_selection_errors_replace_remove_and_publish(self):
        p = self.page
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff/items/new')
        upload = p.locator('#photo')
        for payload in [
            {'name': 'unsafe.svg', 'mimeType': 'image/svg+xml', 'buffer': b'<svg xmlns="http://www.w3.org/2000/svg"/>'},
            {'name': 'large.png', 'mimeType': 'image/png', 'buffer': b'x' * (5 * 1024 * 1024 + 1)},
            {'name': 'broken.png', 'mimeType': 'image/png', 'buffer': b'not an image'}]:
            upload.set_input_files(payload)
            expect(p.locator('.error-summary')).to_be_focused()
            expect(upload).to_have_attribute('aria-invalid', 'true')
        for shade in [160, 210]:
            upload.set_input_files({'name': 'fictional-item.png', 'mimeType': 'image/png', 'buffer': png_bytes(shade)})
            p.wait_for_function("() => document.querySelector('#photo-preview')?.complete && document.querySelector('#photo-preview')?.naturalWidth > 0")
            photo_url = p.locator('#photo-preview').get_attribute('src')
            self.assertTrue(photo_url.startswith('blob:'))
            if shade == 160:
                first_photo = photo_url
            else:
                self.assertNotEqual(first_photo, photo_url)
        p.locator('#photo-remove').click()
        p.get_by_role('button', name='Preview public listing').click()
        expect(upload).to_have_attribute('aria-invalid', 'true')
        p.locator('#photo-demo').click()
        expect(p.locator('#photo-preview')).to_have_attribute('src', '/mock-assets/item-placeholder.svg')
        upload.set_input_files({'name': 'fictional-item.png', 'mimeType': 'image/png', 'buffer': png_bytes()})
        p.wait_for_function("() => document.querySelector('#photo-preview')?.complete && document.querySelector('#photo-preview')?.naturalWidth > 0")
        selected_photo = p.locator('#photo-preview').get_attribute('src')
        for field, value in [('Item title', 'Fictional photographed pencil case'),
                             ('Public description', 'Purple pencil case shown in a local test photograph.'),
                             ('Color', 'purple'), ('Broad found location', 'Art room'),
                             ('Date found', '2026-10-25'), ('Staff storage location', 'Fictional cabinet C')]:
            p.get_by_label(field, exact=True).fill(value)
        p.get_by_label('Image description').fill('Fictional purple pencil case test photograph')
        p.get_by_role('button', name='Preview public listing').click()
        expect(p.locator('#public-preview img')).to_have_attribute('src', selected_photo)
        p.get_by_role('button', name='Publish demo item').click()
        self.ready()
        item_id = p.url.rsplit('/', 1)[1]
        self.control('persona', 'anonymous')
        self.route(SCHOOL + '/items/' + item_id)
        expect(p.locator('main img')).to_have_attribute('src', selected_photo)
        self.assertEqual(p.evaluate('localStorage.length + sessionStorage.length'), 0)

    def test_oversized_live_photos_are_compressed_in_the_browser(self):
        results = self.page.evaluate("""async () => {
          const {preparePhoto, MAX_PHOTO_BYTES} = await import('/src/interface/compress-photo.ts');
          const canvas = document.createElement('canvas');
          canvas.width = 2400; canvas.height = 1800;
          const context = canvas.getContext('2d');
          const pixels = context.createImageData(canvas.width, canvas.height);
          let state = 123456789;
          for (let i = 0; i < pixels.data.length; i += 4) {
            state ^= state << 13; state ^= state >>> 17; state ^= state << 5;
            pixels.data[i] = state & 255;
            pixels.data[i + 1] = (state >>> 8) & 255;
            pixels.data[i + 2] = (state >>> 16) & 255;
            pixels.data[i + 3] = 255;
          }
          context.putImageData(pixels, 0, 0);
          const results = [];
          for (const type of ['image/jpeg', 'image/png', 'image/webp']) {
            let blob = await new Promise(resolve => canvas.toBlob(resolve, type, 1));
            if (type === 'image/jpeg') {
              // EXIF orientation 6: the real browser decoder must rotate once.
              const bytes = new Uint8Array(await blob.arrayBuffer());
              const exif = new Uint8Array([255,225,0,34,69,120,105,102,0,0,73,73,42,0,8,0,0,0,1,0,18,1,3,0,1,0,0,0,6,0,0,0,0,0,0,0]);
              blob = new Blob([bytes.slice(0, 2), exif, bytes.slice(2)], {type});
            }
            const original = new File([blob], 'synthetic.' + type.split('/')[1], {type});
            const prepared = await preparePhoto(original);
            const bitmap = await createImageBitmap(prepared);
            results.push({type, original:original.size, prepared:prepared.size,
              outputType:prepared.type, width:bitmap.width, height:bitmap.height,
              changed:prepared !== original, limit:MAX_PHOTO_BYTES});
            bitmap.close();
          }
          canvas.width = canvas.height = 2;
          const smallBlob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
          const small = new File([smallBlob], 'small.png', {type:'image/png'});
          // A low-entropy camera image can exceed the server's pixel limit while fitting under 4 MiB.
          canvas.width = 4800; canvas.height = 4500;
          const cameraBlob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg'));
          const camera = new File([cameraBlob], 'large-camera.jpg', {type:'image/jpeg'});
          const resized = await preparePhoto(camera, {validateSmallPhoto:true});
          const cameraPreview = await createImageBitmap(resized);
          const cameraDimensions = [cameraPreview.width, cameraPreview.height];
          cameraPreview.close();
          return {results, smallUnchanged:(await preparePhoto(small)) === small,
            cameraSourceBytes:camera.size, cameraDimensions, maxBytes:MAX_PHOTO_BYTES};
        }""")
        self.assertTrue(results['smallUnchanged'], 'Photos already within the upload limit must keep their original bytes')
        self.assertLess(results['cameraSourceBytes'], results['maxBytes'])
        self.assertEqual(max(results['cameraDimensions']), 2000, 'Intake must resize phones above the server pixel limit')
        for result in results['results']:
            with self.subTest(type=result['type']):
                self.assertGreater(result['original'], result['limit'], 'The fixture must actually exceed the upload limit')
                self.assertTrue(result['changed'])
                self.assertGreater(result['prepared'], 0)
                self.assertLessEqual(result['prepared'], result['limit'])
                self.assertIn(result['outputType'], ['image/jpeg', 'image/webp'])
                self.assertLessEqual(max(result['width'], result['height']), 2000)
                expected_ratio = 3 / 4 if result['type'] == 'image/jpeg' else 4 / 3
                self.assertAlmostEqual(result['width'] / result['height'], expected_ratio, places=2)

    def test_foreground_intake_on_phones(self):
        fixture = Path(__file__).parent / 'intake-review/container.png'
        for width in [320, 375, 390, 430]:
            with self.subTest(width=width), self.browser.new_context(
                viewport={'width': width, 'height': 844}, is_mobile=True,
                device_scale_factor=2, has_touch=True,
            ) as context:
                p = context.new_page()
                p.on('pageerror', lambda err: self.errors.append(str(err)))
                p.goto(BASE + '/intake-review')
                title = p.get_by_label('Item title', exact=True)
                title.fill('Discarded draft')
                title.fill('')
                p.get_by_label('Choose or take an item photo').set_input_files(fixture)
                expect(title).to_have_value('Gray bottle')
                expect(p.locator('#category')).to_have_value('bottle')
                expect(p.locator('#color')).to_have_value('gray')
                expect(p.locator('#publicDescription')).to_have_value('A gray bottle shown in the photo.')
                found = p.get_by_label('Date found')
                for value in ['', '2026-01-01']:
                    found.fill(value)
                    expect(found).to_have_value(value)
                    bounds = found.evaluate("""node => {
                      const card = node.closest('.card');
                      const box = card.getBoundingClientRect(), style = getComputedStyle(card);
                      const input = node.getBoundingClientRect();
                      return [input.left, input.right, box.left + card.clientLeft + parseFloat(style.paddingLeft),
                        box.left + card.clientLeft + card.clientWidth - parseFloat(style.paddingRight),
                        document.documentElement.scrollWidth, innerWidth];
                    }""")
                    self.assertGreaterEqual(bounds[0] + 1, bounds[2], bounds)
                    self.assertLessEqual(bounds[1], bounds[3] + 1, bounds)
                    self.assertLessEqual(bounds[4], bounds[5], bounds)
                p.locator('#foundLocation').fill('Fixture lobby')
                p.locator('#verificationNotes').fill('Synthetic hidden mark')
                p.locator('#storageLocation').fill('Synthetic cupboard')
                p.get_by_role('button', name='Preview public listing').click()
                preview = p.locator('#public-preview')
                expect(preview).to_contain_text('Gray bottle')
                expect(preview).not_to_contain_text('Synthetic hidden mark')
                expect(preview).not_to_contain_text('Synthetic cupboard')
                p.get_by_role('button', name='Back to editing').click()
                p.locator('#detections').select_option('background')
                p.get_by_role('button', name='Suggest item details').click()
                expect(p.locator('#intake-photo-status')).to_contain_text('could not be identified')
                for field in ['title', 'category', 'color', 'publicDescription']:
                    expect(p.locator('#' + field)).to_have_value('')
                title.fill('Staff title')
                p.locator('#detections').select_option('both')
                p.get_by_role('button', name='Suggest item details').click()
                expect(p.locator('#color')).to_have_value('gray')
                expect(title).to_have_value('Staff title')
                p.get_by_role('button', name='Remove photo').click()
                expect(title).to_have_value('Staff title')
                expect(p.locator('#category')).to_have_value('')

    def test_live_intake_ignores_stale_suggestions_and_reconciles_a_lost_upload_response(self):
        p = self.page
        p.evaluate("""async () => {
          const {staffView} = await import('/src/interface/staff.ts');
          const root = document.createElement('main');
          document.querySelector('#app').replaceWith(root);
          const state = window.__intake = {requests:[], created:[], uploads:[], lookupCount:0, path:null};
          const unavailable = {ok:false,error:{code:'INTERNAL_ERROR',message:'Try again.',requestId:'test'}};
          const view = await staffView({
            url:new URL('/o/test-school/staff/items/new', location.origin), orgSlug:'test-school', orgName:'Test School',
            navigate:path => {state.path = path}, api:{
              live:true, listStaffInventory:async () => ({ok:true,data:{}}),
              createItem:async item => {state.created.push(item); return {ok:true,data:{id:'item-1'}}},
              getStaffItem:async () => ++state.lookupCount === 1 ? unavailable : {ok:true,data:{photos:[{id:'photo-1',status:'pending'}]}},
              photos:{
                identify:async (slug, file, signal) => new Promise(resolve => state.requests.push({name:file.name,signal,resolve})),
                upload:async (slug, itemId, file) => {state.uploads.push({slug,itemId,name:file.name}); return unavailable}
              }
            }
          });
          root.innerHTML = view.html;
          view.bind(root);
        }""")
        upload = p.get_by_label('Choose or take an item photo')
        camera = p.locator('#intake-photo-camera')
        identify = p.get_by_role('button', name='Suggest item details')
        expect(camera).to_have_attribute('capture', 'environment')
        expect(identify).to_be_disabled()
        upload.set_input_files({'name':'first.png','mimeType':'image/png','buffer':png_bytes()})
        p.wait_for_function('() => window.__intake.requests.length === 1')
        expect(identify).to_be_disabled()
        camera.set_input_files({'name':'second.png','mimeType':'image/png','buffer':png_bytes(240)})
        p.wait_for_function('() => window.__intake.requests.length === 2')
        title = p.get_by_label('Item title')
        title.fill('Staff-corrected item title')
        p.evaluate("""() => {
          const [first, second] = window.__intake.requests;
          if (!first.signal.aborted) throw new Error('Stale request was not cancelled');
          second.resolve({ok:true,data:{title:'Red bottle',publicDescription:'A red bottle with a black lid.',category:'bottle',color:'red'}});
          first.resolve({ok:true,data:{title:'Stale backpack',publicDescription:'Stale description.',category:'bag',color:'blue'}});
        }""")
        expect(p.locator('#intake-photo-status')).to_contain_text('Suggestions are ready')
        expect(title).to_have_value('Staff-corrected item title')
        expect(p.get_by_label('Public description')).to_have_value('A red bottle with a black lid.')
        expect(p.get_by_label('Category')).to_have_value('bottle')
        expect(p.get_by_label('Color')).to_have_value('red')
        expect(identify).to_be_enabled()
        self.assertEqual(p.evaluate('window.__intake.created'), [])
        if os.environ.get('AXE_SCRIPT'):
            p.evaluate(Path(os.environ['AXE_SCRIPT']).read_text())
            violations = p.evaluate("""async () => (await axe.run('main', {runOnly:{type:'tag',
              values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v =>
              ({id:v.id,nodes:v.nodes.map(n=>n.target)}))""")
            self.assertEqual(violations, [])
        p.get_by_label('Broad found location').fill('Library')
        p.get_by_label('Date found').fill('2026-01-01')
        p.get_by_label('Identifying notes (required)').fill('Fictional hidden mark')
        p.get_by_label('Staff storage location').fill('Private cabinet')
        p.get_by_role('button', name='Preview public listing').click()
        expect(p.locator('#public-preview')).not_to_contain_text('Fictional hidden mark')
        p.get_by_role('button', name='Save listing with photo').click()
        retry = p.get_by_role('button', name='Retry photo upload')
        expect(retry).to_be_enabled()
        expect(p.get_by_role('link', name='Open saved listing')).to_have_attribute('href', '/o/test-school/staff/items/item-1')
        retry.click()
        expect(p.locator('#intake-save-status')).to_contain_text('couldn’t check whether the photo was uploaded')
        retry.click()
        p.wait_for_function("() => window.__intake.path === '/o/test-school/staff/items/item-1'")
        self.assertEqual(p.evaluate('window.__intake.created.length'), 1)
        self.assertEqual(p.evaluate('window.__intake.uploads'), [
            {'slug':'test-school','itemId':'item-1','name':'second.png'}
        ])

    def test_live_photo_panel_compresses_once_and_keeps_failures_local(self):
        p = self.page
        p.evaluate("""async () => {
          const {photoPanel, bindPhotoPanel} = await import('/src/interface/live-photos.ts');
          const root = document.createElement('section'); root.id = 'live-photo-test';
          root.innerHTML = photoPanel({status:'available'}, []);
          document.querySelector('#app').replaceWith(root);
          window.__photoUploads = []; window.__photoRefreshes = 0;
          bindPhotoPanel(root, {orgSlug:'test-school', refresh:() => window.__photoRefreshes++, api:{photos:{
            upload:async (slug, itemId, file) => {
              window.__photoUploads.push({size:file.size,type:file.type});
              await new Promise(resolve => {window.__finishPhotoUpload = resolve});
              return {ok:true,data:{id:'test-photo',status:'pending'}};
            }
          }}}, 'test-item');
        }""")
        upload = p.get_by_label('Choose item photo')
        # A valid PNG with uncompressed image rows genuinely exceeds 4 MiB.
        def chunk(kind, data):
            return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
        large = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', 1400, 1000, 8, 6, 0, 0, 0))
                 + chunk(b'IDAT', zlib.compress((b'\0' + bytes([80, 90, 120, 255]) * 1400) * 1000, level=0))
                 + chunk(b'IEND', b''))
        self.assertGreater(len(large), 4 * 1024 * 1024)
        upload.set_input_files({'name':'large.png','mimeType':'image/png','buffer':large})
        p.locator('#photo-upload').evaluate("form => {form.requestSubmit(); form.requestSubmit();}")
        p.wait_for_function('() => window.__photoUploads.length === 1')
        expect(p.locator('#photo-upload button[type=submit]')).to_be_disabled()
        self.assertLessEqual(p.evaluate('window.__photoUploads[0].size'), 4 * 1024 * 1024)
        p.evaluate('window.__finishPhotoUpload()')
        p.wait_for_function('() => window.__photoRefreshes === 1')
        expect(p.locator('#photo-upload button[type=submit]')).to_be_enabled()
        self.assertEqual(p.evaluate('window.__photoUploads.length'), 1)

        for name, mime, content in [
                ('unsafe.svg', 'image/svg+xml', b'<svg/>' + bytes(4 * 1024 * 1024)),
                ('broken.png', 'image/png', bytes(4 * 1024 * 1024 + 1)),
                ('animated.png', 'image/png', large[:33] + chunk(b'acTL', struct.pack('!II', 2, 0)) + large[33:]),
                ('too-many-pixels.png', 'image/png', large[:8] + chunk(b'IHDR', struct.pack('!IIBBBBB', 5000, 8001, 8, 6, 0, 0, 0)) + large[33:]),
                ('too-large.png', 'image/png', bytes(32 * 1024 * 1024 + 1))]:
            with self.subTest(file=name):
                upload.set_input_files({'name':name,'mimeType':mime,'buffer':content})
                p.get_by_role('button', name='Upload for private review').click()
                expect(p.locator('#photo-upload .error-summary')).to_be_focused()
                expect(upload).to_have_attribute('aria-invalid', 'true')
                expect(p.locator('#photo-upload button[type=submit]')).to_be_enabled()
                self.assertEqual(p.evaluate('window.__photoUploads.length'), 1, 'Preparation failures must not send an upload')

    def test_latest_route_loading_resize_text_and_reduced_motion(self):
        p = self.page
        self.control('scenario', 'slow')
        p.evaluate("history.pushState({}, '', '/o/cedar-grove/search?q=duffel'); dispatchEvent(new PopStateEvent('popstate'))")
        expect(p.locator('.loading-state')).to_be_visible()
        p.evaluate("history.pushState({}, '', '/sign-in'); dispatchEvent(new PopStateEvent('popstate'))")
        self.ready()
        p.wait_for_timeout(4000)
        self.assertEqual(p.url, BASE + '/sign-in')
        expect(p.locator('h1')).to_have_text('Pick up where you left off.')
        self.control('scenario', 'normal')
        self.control('persona', 'staff')
        p.emulate_media(reduced_motion='reduce')
        p.evaluate("document.documentElement.style.fontSize='200%'")
        for path in [SCHOOL + '/search', SCHOOL + '/staff', SCHOOL + '/items/item-duffel/claim']:
            self.route(path)
            self.assertFalse(p.evaluate('document.documentElement.scrollWidth > innerWidth'), path)
            p.locator('.skip-link').focus()
            p.keyboard.press('Enter')
            expect(p.locator('main')).to_be_focused()
        p.evaluate("document.querySelector('main').insertAdjacentHTML('beforeend','<span class=spinner id=motion-check></span>')")
        self.assertEqual(p.locator('#motion-check').evaluate('n=>getComputedStyle(n).animationName'), 'none')

    def test_navigation_races_keyboard_and_invalid_search(self):
        p = self.page
        self.route(SCHOOL + '/search?from=2026-02-31&q=%3Cscript%3E')
        expect(p.locator('#from')).to_have_value('2026-02-31')
        expect(p.locator('.error-summary')).to_be_focused()
        self.assertEqual(p.locator('main script').count(), 0)
        self.control('persona', 'student')
        self.control('scenario', 'slow')
        self.route(SCHOOL + '/items/item-duffel/claim')
        p.get_by_label('How can staff tell this belongs to you?').fill('Fictional purple jump rope in the inner pocket.')
        p.get_by_role('button', name='Send private claim').click()
        p.get_by_role('button', name='Sign out').click()
        self.ready()
        p.wait_for_timeout(2200)
        self.assertEqual(p.url, BASE + '/')
        expect(p.locator('#ownershipEvidence')).to_have_count(0)
        self.control('scenario', 'normal')
        p.keyboard.press('Control+Home')
        p.locator('.skip-link').focus()
        p.keyboard.press('Enter')
        self.assertTrue(p.evaluate("document.activeElement.id === 'main'"))

    def test_retry_restores_keyboard_focus_after_page_replacement(self):
        p = self.page
        # One failed read followed by a successful retry, through the real mount seam.
        p.evaluate("""async () => {
          const {mountLostLink} = await import('/src/interface/app.ts');
          const {createMockApi,createMockStore} = await import('/src/mocks/client.ts');
          const api = createMockApi(createMockStore());
          let failed = false;
          const transport = {...api,listOrganizations:async () => {
            if (!failed) {failed=true;return {ok:false,error:{code:'INTERNAL_ERROR',message:'Please retry.',requestId:'test'}};}
            return api.listOrganizations();
          }};
          history.replaceState({},'', '/o/cedar-grove/search');
          window.__retryApp = mountLostLink(document.querySelector('#app'),{
            getApi:()=>transport,getSession:()=>null,signOut:()=>{}});
        }""")
        expect(p.locator('h1')).to_have_text('We couldn’t load this page')
        self.keyboard_activate(p.get_by_role('button', name='Try again', exact=True))
        expect(p.locator('h1')).to_have_text("Let's find your item.")
        expect(p.locator('h1')).to_be_focused()
        p.keyboard.press('Tab')
        expect(p.get_by_label('Describe your item')).to_be_focused()

    def test_staff_refresh_announces_updated_claim_to_keyboard_users(self):
        p = self.page
        self.control('persona', 'staff')
        self.route(SCHOOL + '/staff/claims/claim-pending')
        self.keyboard_activate(p.get_by_role('button', name='Approve for collection'))
        expect(p.get_by_role('heading', name='Record physical handover')).to_be_visible()
        expect(p.locator('h1')).to_be_focused()
        self.keyboard_activate(p.get_by_label('I confirm'), 'Space')
        self.keyboard_activate(p.get_by_role('button', name='Mark item returned'))
        expect(p.locator('main')).to_contain_text('The physical handover has been recorded.')
        expect(p.locator('h1')).to_be_focused()

    def test_phone_text_resize_and_reduced_motion(self):
        p = self.page
        self.control('persona', 'staff')
        p.set_viewport_size({'width': 320, 'height': 640})
        p.emulate_media(reduced_motion='reduce')
        p.evaluate("document.documentElement.style.fontSize=(parseFloat(getComputedStyle(document.documentElement).fontSize)*2)+'px'")
        for path in ['/', SCHOOL + '/search', SCHOOL + '/items/item-duffel',
                     SCHOOL + '/items/item-duffel/claim', '/my/claims',
                     '/my/claims/claim-approved', SCHOOL + '/staff',
                     SCHOOL + '/staff/items', SCHOOL + '/staff/items/new',
                     SCHOOL + '/staff/items/item-jacket',
                     SCHOOL + '/staff/claims/claim-pending']:
            self.route(path)
            p.evaluate('async () => {await document.fonts.ready}')
            self.assertFalse(p.evaluate('document.documentElement.scrollWidth > innerWidth'), path)
            for control in p.locator('main input:not([type=hidden]), main textarea, main select, main button').all():
                if not control.is_visible():
                    continue
                control.scroll_into_view_if_needed()
                bounds = control.bounding_box()
                self.assertIsNotNone(bounds, path)
                self.assertGreaterEqual(bounds['x'], 0, path)
                self.assertLessEqual(bounds['x'] + bounds['width'], 321, path)
        p.screenshot(path='/tmp/lostlink-phone-text-200.png', full_page=True)

    def test_phone_layout_groups_navigation_filters_and_item_details(self):
        p = self.page
        p.emulate_media(reduced_motion='reduce')
        self.control('persona', 'staff')
        p.set_viewport_size({'width': 320, 'height': 640})
        self.route(SCHOOL + '/staff')
        links = p.locator('.main-nav a').all()
        self.assertEqual(len(links), 3)
        self.assertEqual(len({link.bounding_box()['y'] for link in links}), 1)

        for width in [320, 390]:
            p.set_viewport_size({'width': width, 'height': 844})
            self.route(SCHOOL + '/search')
            for first, second in [('#category', '#color'), ('#from', '#to')]:
                with self.subTest(width=width, fields=(first, second)):
                    left = p.locator(first).bounding_box()
                    right = p.locator(second).bounding_box()
                    if width == 320:
                        self.assertGreaterEqual(right['y'], left['y'] + left['height'])
                    else:
                        self.assertAlmostEqual(left['y'], right['y'], delta=1)
                        self.assertGreaterEqual(right['x'], left['x'] + left['width'])

        for path in [SCHOOL + '/staff', SCHOOL + '/staff/items']:
            self.route(path)
            status = p.locator('.status-filter select').bounding_box()
            apply = p.get_by_role('button', name='Apply filter').bounding_box()
            self.assertGreaterEqual(apply['x'], status['x'] + status['width'])
            self.assertAlmostEqual(apply['y'] + apply['height'], status['y'] + status['height'], delta=1)

        self.route(SCHOOL + '/items/item-duffel')
        heading = p.locator('.item-detail .page-heading').bounding_box()
        photo = p.locator('.item-detail .detail-image').bounding_box()
        self.assertGreaterEqual(photo['y'], heading['y'] + heading['height'])
        p.set_viewport_size({'width': 1440, 'height': 1000})
        heading = p.locator('.item-detail .page-heading').bounding_box()
        photo = p.locator('.item-detail .detail-image').bounding_box()
        self.assertAlmostEqual(photo['y'], heading['y'], delta=1)
        self.assertLessEqual(photo['x'] + photo['width'], heading['x'])

    def test_responsive_pages_landmarks_and_screenshots(self):
        p = self.page
        routes = ['/', SCHOOL + '/search', SCHOOL + '/items/item-duffel', '/sign-in', '/my/claims',
                  '/my/claims/claim-approved',
                  SCHOOL + '/items/item-duffel/claim', SCHOOL + '/staff',
                  SCHOOL + '/staff/items', SCHOOL + '/staff/items/new',
                  SCHOOL + '/staff/items/item-jacket', SCHOOL + '/staff/claims/claim-pending']
        self.control('persona', 'staff')
        for width in [320, 390, 768, 1440]:
            p.set_viewport_size({'width': width, 'height': 1000})
            for path in routes:
                self.route(path)
                self.assertEqual(p.locator('h1').count(), 1, path)
                self.assertEqual(p.locator('main').count(), 1)
                p.wait_for_function("[...document.querySelectorAll('.brand-mark img')].every(image => image.complete && image.naturalWidth > 0)")
                self.assertFalse(p.evaluate('document.documentElement.scrollWidth > innerWidth'), f'{width}: {path}')
            self.route(SCHOOL + '/search')
            p.screenshot(path=f'/tmp/lostlink-search-{width}.png', full_page=True)
        self.route(SCHOOL + '/staff')
        p.screenshot(path='/tmp/lostlink-staff.png', full_page=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
