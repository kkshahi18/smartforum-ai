from html.parser import HTMLParser
import nh3


def sanitize(value: str) -> str:
    return nh3.clean(
        value,
        tags={
            "p",
            "br",
            "strong",
            "em",
            "u",
            "s",
            "h1",
            "h2",
            "h3",
            "ul",
            "ol",
            "li",
            "a",
            "blockquote",
            "pre",
            "code",
            "hr",
        },
        attributes={"a": {"href", "title"}},
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
    )


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def visible_text(value: str) -> str:
    parser = TextParser()
    parser.feed(value)
    return " ".join(parser.parts)
