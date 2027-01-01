# 制作细则

## 工作目录与环境

使用 Python 3.10 或更新版本。脚本参数 JOB、INPUT 等是路径占位符。将 JOB 解析为独立可写的制作目录。每次运行选择不存在的结果目录，如 check、check-b、preview、cut-b。导入工具逐次建立日期目录、同日 b、c 等后缀，绝不清空已有文件。不要在技能安装目录内积累用户素材。

- 读取简报、生成文案包与复盘仅用标准库。导入器提取主要 DOCX 正文、表格文字和图片对应关系，不会访问外链。浏览核对页眉、文本框和图片说明，扫描稿先做 OCR。
- 预览需 Pillow 和带中文字形的字体。可设置 KANDIAN_FONT 指向具体字体文件。
- 合成需含 libx264、AAC、atempo 的 FFmpeg，可用 KANDIAN_FFMPEG 指向可执行文件。用 ffprobe 检查成品。默认云希需 edge-tts 和联网。使用该服务会发送核准的口播文字，不发送整份简报。不得把未授权的内部信息发给外部服务。需要离线时，使用本地逐句 WAV。
- 标准竖屏命令使用精准硬切。需要动态讲解时，先用真实视频或自绘图表制作与口播相符的插段。可在外部剪辑中加短叠化，补偿重叠时间。精确改单个切点、定制布局和横屏按要求另行编辑。

## 计划文件

用 examples/inbox.json 了解完整格式。新稿从空白核查记录开始，默认 reviewed 为 false。按下列约定生成 JSON。

- date 是 YYYYMMDD，mode 为 short、deep 或 digest。topic 为唯一主题或合辑主线，hook 为 A 或 B。titles.A、titles.B 是两个备选标题。summary 交代结论、边界及必要假设，question 留具体问题。simulation 默认为 false。
- 新计划用 openings 保存 A 和 B 的 head、say、visual 以及选择理由 reason。选中项的三项内容要和第一镜一致。工具会将两个备选开场和选择理由写入 hooks.md。已有单独 hooks.md 的旧计划可以沿用原格式。
- shots 每行是一个配音单元，role 依次为 hook、evidence、explain，允许多个证据、解释或 limit，最后 close。say 是实际读音，caption 是同义短字幕，head 是镜头短标题，visual 是可执行的画面描述。首句建议 9 到 13 个汉字。把长句按意义切开，不要把语音数字直接读成一串字符。
- facts 和 terms 每行包含 label、quote、source、status。quote 是能在某条 say 中逐字找到的片段，source 是核实后的完整 HTTP(S) 链接。fixed 还需 before。仅在核实全部口播后，按顺序将最终每条 say 录入 checked_shots。未核实不能靠拷贝数组来获得通过。同一镜头涉及多个主张时分行列证。
- 新闻画面填写相对计划文件的 asset 与简短 credit。实际文件必须在制作目录中。若为视频，用 start 指定片段起点秒数，预留足够长度。原视频声音不混入成片。图片默认完整等比缩放，detail 可选填原图像素 [左, 上, 右, 下] 做局部特写。记录出处及使用条件到 sources.md，按素材要求补全说明栏署名。
- 模拟教学可用自绘图或 number、label 的数值卡。另填 detail_text 作为说明，或 grid 对象，含 highlight（0 到 100 的整数）及 legend，表示百格图中标红多少格及其含义。卡片只用于明确标为 simulation 的示例。数字间的计算关系要独立验算。示例解释真实概念，但不代表产品实测。
- 计划必须一直保留在素材所在目录。输出的 episode.json 是记录副本，重做时仍使用原计划路径。

## 示例镜头与画面

以一条有完整来源的评测为例，开场展示总排名和某个分项的可能差异。先展示标题、日期、机构，再聚焦原始表格的两行，最后加简明解释。无可核实的排名就删掉该新闻数字。不能用真实厂商名字配模拟成绩。

英文长截图先用约 1 秒交代出处，给约 3 秒显示放大的关键句，再用约 4 秒解释含义。保留范围、否定、单位和限定词。不要把完整论文缩成手机上几乎读不见的一条。原图全貌与局部可分别使用一镜。正文图片已足够时不要为了凑运动画面插入无关素材。

对素材要逐个核实使用权和画面含义。优先对应机构的可用演示片段、作者提供的图表或真实操作录屏。网页空白就换来源。不要下载音乐。数学图解先验算，保留坐标、单位和图例。剪辑时不要套屏幕边框或用假终端。首屏、关键数字与对白应当能在手机宽度下看清。

## 运行

在技能根目录执行，实际文件路径替换 JOB。对含空格路径加引号。

```sh
python scripts/episode.py JOB/plan.json JOB/check
python scripts/render.py JOB/plan.json JOB/preview --preview
python scripts/render.py JOB/plan.json JOB/cut --yunxi
```

离线成片将最后一行替换为 `python scripts/render.py JOB/plan.json JOB/cut --voice-dir JOB/voice`。放入已校对、已调速且与每条 say 对齐的 001.wav、002.wav 等。不重复加速。若完全离线，必须已有核查依据。运行时调整措辞后，重新检查资料并另建新目录。

工具为每段配音测长，将每段末尾用不足一帧的静音补齐至 25 fps 边界。按分句边界写 SRT 并将字幕绘入画面。标点换空格，保留小数、百分号、英文连字符和型号。实测开场超过三秒或总长超出对应模式即中止，依据提示重新剪稿。视频插段只使用画面，不足时中止。运行成功后检查分段衔接、术语发音和真实画面，确认无黑帧、跳字、切词与遮挡。

用 `ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,duration:format=duration -of json FILE.mp4` 检查文件参数。逐句回听，重点看前 3 秒和最后一句，确认首尾无截断、字幕与配音相符。竖屏是唯一默认成片。只在用户要求时加横屏。
