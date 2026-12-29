"""Safety rules for the GitHub workflows, so a later edit can't quietly drop one."""
import pathlib, re, unittest

GITHUB = pathlib.Path(__file__).resolve().parents[3] / ".github"


class Workflows(unittest.TestCase):
    def read(self, name):
        """The workflow without its comments."""
        return re.sub(r"(^|\s)#.*", "", (GITHUB / "workflows" / name).read_text(), flags=re.M)

    def test_the_job_that_can_write_never_runs_on_pull_requests(self):
        self.assertNotIn("pull_request", self.read("weather-header.yml"))

    def test_the_job_for_pull_requests_can_only_read(self):
        text = self.read("tests.yml")
        self.assertIn("contents: read", text)
        self.assertNotRegex(text, r": write|secrets\.|pull_request_target")

    def test_the_age_of_the_picture_reaches_the_script(self):
        text = self.read("weather-header.yml")
        self.assertRegex(text, r"(?m)^        id: published$")
        self.assertIn('echo "at=${at}" >> "$GITHUB_OUTPUT"', text)
        self.assertIn("PUBLISHED_AT: ${{ steps.published.outputs.at }}", text)
        self.assertRegex(text, r'run: python3 \S+/update_header\.py .*--published-at "\$PUBLISHED_AT"')

    def test_every_workflow(self):
        for path in sorted((GITHUB / "workflows").glob("*.yml")):
            text = self.read(path.name)
            with self.subTest(path.name):
                self.assertIn("timeout-minutes:", text)
                self.assertIn("persist-credentials: false", text)
                for action in re.findall(r"uses:\s*(\S+)", text): self.assertRegex(action, r"@[0-9a-f]{40}$")

    def test_the_packages_are_pinned(self):
        lines = (GITHUB.parent / "Assets/weather-header/requirements.txt").read_text().split()
        self.assertEqual([line.split("==")[0] for line in lines], ["Pillow", "numpy"])
        for line in lines: self.assertRegex(line, r"^\w+==\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
