# AI 看点 2 · ai-kandian2

将你已经筛选好的网络资讯、Word 简报、文章链接和图片做成中文竖屏视频。沿用 AI 看点的素材来源、事实核对、术语复查和云希配音。新版增加单题剪辑、手机分镜、发布文案和首日与七日复盘。

## 这样使用

把此仓库的根目录作为一个完整技能导入支持 SKILL.md 的工具，保留脚本和参考文件。与 ai-kandian1 分开安装。两个技能并存时点名调用，避免误选旧版。入口为 [SKILL.md](SKILL.md)。

> 用 $ai-kandian2 根据我上传的 Word 简报做一条 AI 看点。只从我筛好的内容中选一个最能用画面说明的问题。核对原始资料，做一个先让观众猜的开场和一个先给结果的开场，择优做一条 40–50 秒云希配音竖屏短片，附标题、说明和其余选题。不要发布。

| 想要的结果 | 可以追加的要求 |
| --- | --- |
| 指定新闻 | 只讲第二条，不另找热点，放大论文里的关键证据 |
| 拆系列 | 三条各做一集，未核实的数字删掉，保留更正清单 |
| 保留原有时长 | 用深度版讲透一个问题，或用合辑版把全部核实过的内容做成一条 2:30–2:50 视频 |
| 只做策划 | 只出两套开场、口播、分镜、标题与说明，不要生成语音 |
| 两周复盘 | 按我上传的 trial.csv 比较首日播放与七日深度观看，给出复测建议 |

## 本地试跑

技能负责读稿、选题、查证与剪辑决策，Python 工具处理可重复的步骤。无需把自己的资料上传到 GitHub。请在仓库根目录执行示例。演示输出目录不能已存在，重跑请换目录。

**仅检查文案、导入文档和建立复盘表** 需要 Python 3.10+，无需 API 密钥。将以下 news.docx 替换成自己的文件，日期换成简报日期。

```sh
python scripts/brief.py news.docx --date 20270101 --root runs
python scripts/episode.py examples/inbox.json runs/sample
python scripts/review.py runs/trial.csv --init
```

**离线查看示例分镜** 需要 Pillow 和中文字体。默认会寻找微软雅黑、苹方或 Noto CJK，必要时设置环境变量 KANDIAN_FONT。示例为模拟收件箱，数据仅供演示，概念见 [Google 机器学习课程](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall)。

```sh
python -m pip install "Pillow>=10.3"
python scripts/render.py examples/inbox.json runs/preview --preview
```

**导出视频** 还要准备含 libx264 与 AAC 的 FFmpeg、ffprobe。选下列一种方式。用云希时只发送已核准的逐句口播给 Edge 语音服务。用已有配音时将对应最终速度的 001.wav、002.wav 等放入 voice 目录。时长不合格请按提示改稿并重新核实。示范稿不会假设不同机器和音源合成后的时长相同。

```sh
python -m pip install -r requirements.txt
python scripts/render.py examples/inbox.json runs/yunxi --yunxi
```

```sh
python scripts/render.py examples/inbox.json runs/offline --voice-dir voice
```

工具不会自动查证事实、抓取新闻、登录频道或上传视频。核查员必须先查看来源。分镜预览不包含实际视频播放，完整导出后还需回看。更多信息见 [制作参数与素材格式](references/production.md) 和 [复盘方法](references/review.md)。

## 验证

自动测试需要安装 Pillow 和中文字体。完整编码测试还需要 FFmpeg 和 ffprobe。

```sh
python -m unittest discover -s tests -v
python tests/encode_smoke.py
```

第二条命令使用本地测试信号和测试视频，在临时目录校验音画时长、编码、字幕及分辨率，无需在线语音。人工场景见 [evals](evals/cases.json)。

## 来源与边界

独立项目，参考 [ai-kandian1 固定版本](https://github.com/maguangqing1208/ai-kandian1/tree/4277724a21b92e1d5aa6be259372b8637372d786) 中的工作方法及频道复盘建议，重新编写指令、脚本和测试。原项目注明早期工作流来自 [mtl28/ai-kandian-video-skill](https://github.com/mtl28/ai-kandian-video-skill/pull/1)。未将上游源码、用户简报、频道统计或视频打包进来。开场和时长为待试验的制作选择，不保证流量。
