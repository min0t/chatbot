import unittest

from html_chat_ui import load_html_view


class HtmlChatUiTests(unittest.TestCase):
    def test_general_chat_uses_index_layout_without_legacy_api_script(self):
        markup, css = load_html_view("index.html")

        self.assertIn('class="side-nav"', markup)
        self.assertIn("일반 AI 대화", markup)
        self.assertNotIn("<script", markup.lower())
        self.assertNotIn("fetch(", markup)
        self.assertIn(":host", css)

    def test_career_chat_uses_main_profile_and_chat_layout(self):
        markup, css = load_html_view("main.html")

        self.assertIn('id="profile-form"', markup)
        self.assertIn('id="chat-form"', markup)
        self.assertIn("나의 진로 프로필", markup)
        self.assertNotIn("<script", markup.lower())
        self.assertNotIn("fetch(", markup)
        self.assertIn(":host", css)


if __name__ == "__main__":
    unittest.main()
