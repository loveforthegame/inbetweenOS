"""What the screen shows while it waits.

Three things went wrong before this: the scanning step promised "a minute or two" for a
hunt that took four to five, the loader was one grey line and a ten pixel dot so a
twenty second CV looked like a dead button, and three slow actions had no loader at all.
"""
from __future__ import annotations

from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def read(rel: str) -> str:
    return (WEB / rel).read_text(encoding="utf-8")


class TestTheCoffeeClip:
    def test_the_file_is_where_the_page_asks_for_it(self):
        assert (WEB / "promo" / "coffee.mp4").exists()

    def test_it_is_served(self, client):
        r = client.get("/static/promo/coffee.mp4")
        assert r.status_code == 200

    def test_a_video_that_cannot_play_leaves_the_words_behind(self):
        js = read("js/components/hunt_live.js")
        # Same honesty as the welcome reel: shown only on canplaythrough, removed on
        # error, and never played at all under reduced motion.
        assert "canplaythrough" in js
        assert "video.remove()" in js
        assert "if (rm)" in js

    def test_the_clip_is_framed_rather_than_dropped_in(self):
        css = read("css/screens.css")
        assert ".coffee .tape" in css and ".coffee .stage" in css

    def test_nothing_claims_a_duration_it_cannot_keep(self):
        ob = read("js/screens/onboarding.js")
        assert "takes a minute or two" not in ob
        assert "four minutes" in read("js/components/hunt_live.js")


class TestEveryLoaderIsVisible:
    def test_the_loader_is_the_prominent_one(self):
        assert 'state-box busy' in read("js/components/ui.js")
        assert ".state-box.busy" in read("css/components.css")

    def test_the_three_actions_that_had_none_now_have_one(self):
        job = read("js/screens/job.js")
        today = read("js/screens/today.js")
        assert "Making your PDF" in job
        assert "Writing it again in the other layout" in job
        assert "Changing that filter" in today

    def test_the_hunt_shows_a_clock_and_a_way_to_stop(self):
        live = read("js/components/hunt_live.js")
        assert "hunt-clock" in live and "hunt-stop" in live
        assert "/api/hunt/cancel" in live
