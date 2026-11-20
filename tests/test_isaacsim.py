"""创建地面和动态方块，推进物理仿真并检查方块下落。需 RTX、驱动和 NVIDIA 许可。"""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
# 首次导入由 NVIDIA 自身显示 EULA；脚本不替用户自动接受。
from isaacsim import SimulationApp

renderer = "RaytracedLighting"
app = SimulationApp({"headless": True, "renderer": renderer, "disable_viewport_updates": True,
                     "width": 640, "height": 480})
try:
    import numpy as np
    from isaacsim.core.api import World
    from isaacsim.core.api.objects import DynamicCuboid

    world = World(stage_units_in_meters=1.0)
    world.scene.add_default_ground_plane()
    cube = world.scene.add(DynamicCuboid(prim_path="/World/TestCube", name="cube",
                                        position=np.array([0.0, 0.0, 2.0]), scale=np.array([0.2, 0.2, 0.2])))
    world.reset()
    initial, _ = cube.get_world_pose()
    for _ in range(120):
        world.step(render=True)
    final, _ = cube.get_world_pose()
    if not float(final[2]) < float(initial[2]) - 0.5:
        raise RuntimeError(f"物理仿真没有产生预期下落：{initial} -> {final}")
    if not -0.1 <= float(final[2]) <= 0.3:
        raise RuntimeError(f"方块未停在地面：{final}")
    report = {"status": "passed", "isaacsim": "5.1.0", "renderer": renderer,
              "scope": "Headless Kit startup and 120 physics steps; no camera output",
              "initial_position": initial.tolist(), "final_position": final.tolist()}
    Path(args.output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
finally:
    app.close()
