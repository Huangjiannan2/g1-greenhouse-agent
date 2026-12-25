import importlib.util
import pytest
from g1_greenhouse_agent.runner import run_mission
pytestmark=pytest.mark.video

def test_dual_view_mp4_is_actually_written(base_config,tmp_path):
    if not all(importlib.util.find_spec(name) for name in ("imageio","PIL","numpy","imageio_ffmpeg")):
        pytest.skip("optional video dependencies unavailable")
    base_config["recording"].update({"frame_every":20,"width":640,"height":240,"fps":5})
    result=run_mission(base_config,tmp_path/"video",video=True)
    video=tmp_path/"video/dual_view.mp4"
    assert result.success and video.stat().st_size>1000
    assert result.metrics["video"]["frames"]>2
    assert result.metrics["video"]["views"]==["top_down","ego_schematic"]
