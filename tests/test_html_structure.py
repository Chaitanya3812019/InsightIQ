"""Every page must have balanced HTML tags (an unclosed <div> breaks the whole layout)."""
from html.parser import HTMLParser

from tests.conftest import post, register_and_login, upload_sample

VOID = {"meta", "link", "input", "br", "hr", "img", "path", "circle", "ellipse", "rect", "line",
        "polyline", "polygon", "source", "col"}


class Balance(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.problems = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.problems.append(f"</{tag}> closes {self.stack[-1] if self.stack else 'nothing'}")
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
        else:
            self.stack.pop()


def check(html, url):
    parser = Balance()
    parser.feed(html)
    assert not parser.problems and not parser.stack, f"{url}: {parser.problems[:3]} {parser.stack[:3]}"


def test_all_pages_have_balanced_tags(client):
    register_and_login(client)
    dataset_id = upload_sample(client)
    urls = ["/login", "/register", "/dashboard", "/datasets", "/datasets/upload",
            f"/datasets/{dataset_id}/quality", "/reports", "/history", "/profile"]
    for url in urls:
        check(client.get(url).get_data(as_text=True), url)
    post(client, f"/datasets/{dataset_id}/clean")
    for url in ("/dashboard", f"/datasets/{dataset_id}/quality", f"/datasets/{dataset_id}/analytics",
                f"/datasets/{dataset_id}/assistant", "/reports", "/datasets"):
        check(client.get(url).get_data(as_text=True), url)
    post(client, "/logout")
    check(client.get("/").get_data(as_text=True), "landing page")
    check(client.get("/nonexistent").get_data(as_text=True), "404 page")
