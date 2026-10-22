# TEST_REPORT v1.6（2026-10-20）

| 项目 | 结果 |
|---|---|
| 开发工作区 `python -m pytest -q` | 343 passed |
| 解压后的独立包（新建 venv，`pip install -r requirements.txt`）`python -m pytest -q` | 335 passed，8 skipped（跳过的是与原始 output/runs/A、EP03_A 逐字比对夹具的测试，包里不带 runs/，属预期） |
| 新增 tests/test_user_rulings_v16.py | 11/11 通过（不会飞拦截/否定放行/他人可飞/主语沿用；尺寸不一致拦截/距离不误判/夹娃娃机怪兽必须20m/EP03 状态库校验） |
| 独立包冒烟：`run_pipeline.py init --run SMOKE_EP03 --episode EP03 --script …` | 成功；`export 01_script_analysis` 成功生成输入包 |
| 独立包冒烟：`check-prompt examples/EP03/prompts/S024.txt`（无 run 上下文） | pass（仅提醒：无上下文时空间声明需人工核对） |
| 反例：S041 改回“临时站高约9m”并加“炎狮神将推进器喷射升空” | 两条“用户裁决”错误都被拦截；原 S041 无错误 |
| EP03_A v6 全集硬 QC（v1.6，含“用户裁决”） | 80/80，episode_errors 空，人工核对 0 |
| 用 20m 状态库回查 EP03_A v5 | 22 段因尺寸不一致被“用户裁决”拦截、15 段另有 20m 下的切头/机位入体几何错误（证明检查有效，也是 v6 返修的依据） |
| 导演 QC | v6 **未做**新的独立导演 QC |
