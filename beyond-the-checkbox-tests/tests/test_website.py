"""Browser regression tests for Beyond the Checkbox (Python + Playwright)."""
import os
from pathlib import Path
import unittest
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
SITE = os.environ.get("SITE_URL")
HTML = Path(os.environ.get("SITE_HTML", ROOT / "index.html"))


class WebsiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        executable = os.environ.get("CHROMIUM_PATH")
        cls.browser = cls.playwright.chromium.launch(
            **({"executable_path": executable} if executable else {})
        )

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 1440, "height": 900})
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        if SITE:
            self.page.goto(SITE, wait_until="load")
        else:
            self.page.set_content(HTML.read_text(encoding="utf-8"), wait_until="load")

    def tearDown(self):
        self.page.close()
        self.assertEqual(self.errors, [], "Unexpected JavaScript errors")

    def test_quiz_feedback(self):
        for choice, feedback in [("yes", "Not quite."), ("no", "Exactly."),
                                 ("unsure", "That is a useful question to keep.")]:
            button = self.page.locator(f'[data-answer="{choice}"]')
            button.click()
            expect(button).to_have_attribute("aria-pressed", "true")
            expect(self.page.locator("#answer")).to_contain_text(feedback)
            expect(self.page.locator('[data-answer][aria-pressed="true"]')).to_have_count(1)

    def test_rough_work_toggle(self):
        button = self.page.locator("#roughBtn")
        expect(self.page.locator("#rough")).to_be_hidden()
        button.click()
        expect(self.page.locator("#rough")).to_be_visible()
        expect(button).to_have_attribute("aria-expanded", "true")
        button.click()
        expect(self.page.locator("#rough")).to_be_hidden()
        expect(button).to_have_attribute("aria-expanded", "false")

    def test_assignment_progress(self):
        for n in range(4):
            self.page.locator(f"#t{n}").check()
            expect(self.page.locator("#pct")).to_have_text(f"{(n + 1) * 25}%")
            self.assertEqual(self.page.locator("#progress").evaluate("el => el.value"), n + 1)
        self.page.locator("#t3").uncheck()
        expect(self.page.locator("#pct")).to_have_text("75%")

    def test_revision_changes_text_not_completion(self):
        self.page.locator("#t0").check()
        self.page.locator("#t1").check()
        draft = self.page.locator("#draftText")
        original = draft.inner_text()
        for revision in ("argument", "sources", "feedback"):
            self.page.locator(f'[data-rev="{revision}"]').click()
            expect(self.page.locator("#pct")).to_have_text("50%")
        self.assertNotEqual(original, draft.inner_text())
        expect(draft).to_contain_text("template creator")
        expect(self.page.locator("#log li")).to_have_count(3)
        expect(self.page.locator("#revisionFeedback")).to_contain_text("50%")
        self.page.locator('[data-rev="feedback"]').click()
        expect(self.page.locator("#log li")).to_have_count(2)
        expect(draft).not_to_contain_text("template creator")

    def test_tracker_reset(self):
        self.page.locator("#t0").check()
        self.page.locator('[data-rev="argument"]').click()
        self.page.locator("#reveal").click()
        self.page.locator("#reset").click()
        expect(self.page.locator("#pct")).to_have_text("0%")
        for n in range(4):
            expect(self.page.locator(f"#t{n}")).not_to_be_checked()
        expect(self.page.locator("#summaryRev")).to_have_text("No revisions selected")
        expect(self.page.locator("#missing")).to_be_hidden()
        expect(self.page.locator("#revisionFeedback")).to_be_hidden()

    def test_workspace_live_preview(self):
        self.page.locator("#stage").select_option(label="Revising")
        self.page.locator("#difficulty").select_option(label="Manageable")
        self.page.locator("#question").fill("How can I explain this?")
        self.page.locator("#next").fill("Try another example.")
        for field, text in [("stage", "Revising"), ("difficulty", "Manageable"),
                            ("question", "How can I explain this?"), ("next", "Try another example.")]:
            expect(self.page.locator(f"#p{field}")).to_have_text(text)
        self.page.locator("#question").fill("")
        expect(self.page.locator("#pquestion")).to_have_text("Not recorded yet")
        self.page.locator("#example").click()
        expect(self.page.locator("#pquestion")).to_contain_text("derivative")

    def test_mobile_and_desktop_layout(self):
        for width in (320, 390, 768, 1440):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": 900})
                self.page.evaluate("document.fonts.ready")
                self.assertTrue(self.page.evaluate(
                    "document.documentElement.scrollWidth <= window.innerWidth + 1"
                ), f"Horizontal page overflow at {width}px")
                expect(self.page.locator("h1")).to_be_visible()
                self.assertTrue(self.page.locator("img").evaluate_all(
                    "imgs => imgs.every(img => img.complete && img.naturalWidth > 0 && img.alt.trim())"
                ), "Missing image or alternative text")

    def test_keyboard_quiz_and_labels(self):
        button = self.page.locator('[data-answer="no"]')
        button.focus()
        button.press("Enter")
        expect(self.page.locator("#answer")).to_contain_text("Exactly.")
        names = {"stage": "Essay stage", "difficulty": "How does this topic feel to study?",
                 "question": "One question I still have", "next": "One thing I want to revisit or revise"}
        for field, name in names.items():
            expect(self.page.locator(f"#{field}")).to_have_accessible_name(name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
