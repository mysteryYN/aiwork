# 论文阅读与证据定位助手

本项目为浙江树人学院《人工智能及其应用》研究生课程期末大作业

面向需要核对英文论文的读者。上传文字型 PDF 后，可以单独检索原文，也可以请本地模型回答并查看原句和 PDF 页码。程序将未通过核验的回答显示为“证据不足”，保留候选段落。页码从 PDF 首页起算。相关性复核有漏判，引用前仍需阅读原文。

## 启动

推荐 Windows 11、64 位 Python 3.13 和已启动的 [Ollama](https://ollama.com/)。首次安装依赖和模型需要网络。实测 Python 3.13.13、Ollama 0.40.22、RTX 5060 Laptop 8 GB。模型为 [Qwen3 4B](https://huggingface.co/Qwen/Qwen3-4B)，量化 Q4_K_M，约 2.5 GB。若没有 GPU，等待时间可能更长。

1. 下载仓库并解压，或运行 `git clone https://github.com/mysteryYN/aiwork.git`，在项目根目录打开终端。
2. 确保 `python --version` 为 3.13，运行 `ollama pull qwen3:4b`。如本地已安装，直接用 `ollama list` 检查即可。
3. Windows 双击 **start.bat**，或在 PowerShell 执行 `.\start.bat`。脚本首次创建 .venv、安装 requirements.txt 并启动浏览器。访问 http://127.0.0.1:8765 ，关闭终端或按 Ctrl+C 停止。请勿用 localhost 替代地址。
4. 若提示离线，先启动 Ollama 桌面端或另开终端执行 `ollama serve`，刷新页面。未接入模型时可以看 PDF、检索、查看保存的结果，问答会提示错误。端口冲突时先在 PowerShell 设置 `$env:PAPER_PORT=8766`。

手动方式适用于已有独立 Python 环境。

```shell
python -m pip install -r requirements.txt
python app.py
```

## 阅读与实验

- **阅读工作台**内置 BERT 和 Sentence-BERT，也可上传单篇不超过 16 MB、120 页的未加密文字型 PDF。只处理可信论文。扫描件需提前 OCR，双栏、公式、表格的读取顺序可能失真。
- **检索与定位**用“WordPiece 词表大小是多少？”查询 BERT。点击检索原文，展开段落。点击提问，正常可看到 30,000 及 PDF 第 4 页。点击页码或手动翻页、放大查阅。
- **拒答与核验**用“BERT 的预训练电费合计是多少美元？”检查证据不足的分支。核验记录允许对本轮回答进行人工判断、写备注并导出 JSON。刷新页面会丢失未导出记录。
- **评测结果**显示 results 的一次实际运行，提供分组、错例筛选与两组引文。新跑的实验保存在其他目录，不会自动替换网页数据。
- Web 服务只监听本机。最近 8 个文档实例留在进程内，停止进程后清除。上传内容不写入项目文件。问题和命中的文本会交给本机 Ollama，请自行确认输入有使用权限。

## 复现

Windows 双击启动后，可在项目根目录另开 PowerShell 执行以下命令。其他系统将可执行文件换为已装依赖的 python。

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe evaluate.py
.\.venv\Scripts\python.exe evaluate.py --run runs/retest01
```

第一条运行 8 项离线测试。第二条从原 PDF 重建索引，检查 26 题各有一对原始输出，复算检索、引文规则与判分，逐条核对 scores.jsonl 和 summary.json，无需模型。第三条实际调用 Ollama，输出目录必须尚不存在。重复运行请换目录。配置见 results/config.json，温度 0、seed 42、关闭思考。模型标签更新、运行库和硬件可能影响回答与耗时。

## 方法和指标

每页单独规范化，切成最长 600 字符的片段，相邻窗口重叠 110 字符，过短片段过滤。英文和数字按词、中文按相邻双字切分，用通用术语表扩展查询。BM25 取 k1=1.5、b=0.75。固定开头组取前四段，检索组按相关性取最多四段。模型只选择段号，页码由程序映射。逐字匹配引文，检查数字和较长英文单词，拦截重复问题与次数、时长的混淆，再结合模型给出的相关性判断决定是否展示。

题集由 AI 辅助按两篇原文整理，每篇 13 题，共 14 道正常、6 道边界、6 道无依据题。pages 是允许引用的 PDF 页码，pattern 是答案匹配的正则表达式。去空格、千分位逗号等后匹配。题目与标注用于开发调试，非独立测试集。两组任务交替执行，标注不进入提示。

| 本次运行 | 固定开头 | 检索 |
|---|---:|---:|
| 候选包含参考页 / 20 | 2 | 19 |
| 最终引用命中 / 20 | 1 | 11 |
| 引用与关键词都命中 / 20 | 1 | 11 |
| 无依据仍作答 / 6，越低越好 | 0 | 1 |
| 任务通过 / 26 | 7 | 16 |
| 模型输入与输出 Token 合计 | 23163 | 26811 |
| 平均每题秒数 | 2.313 | 1.795 |

可答题要求页码与关键词都命中，无依据题要求拒答。候选页命中不保证段落直接含答案。关键词命中也不等于全文语义正确。一次运行的时间包括选段、生成和复核，不含初始化 PDF 索引。无外部付费 API 费用，未计本机电力成本。

S01 将耗时当作次数。增加单位检查后系统拒答，仍按失败计。S12 把维基百科结果当成法语医学问答准确率，表明模型即使摘录真句也会错配任务。不能把自动检查当作最终事实认证。

## 文件

- app.py、web/、start.bat 分别提供本地服务、界面和一键启动。
- reader.py 做分段和 BM25 排序，model.py 调用本机 Ollama，qa.py 负责提示与拒答。
- papers/ 保存两篇原论文与[作者、许可和来源](papers/SOURCES.md)，无需额外下载评测语料。
- cases.jsonl、evaluate.py、test_reader.py 提供题目、配对评测与单元测试。
- results/ 保存最终配置、log.jsonl 原始模型输出、scores.jsonl 逐题得分及 summary.json 汇总。elapsed 是全程秒数，seconds 只统计第一轮生成。日志保留模型原输出，网页拒答时不会显示未核实的草稿。
- pilot/、answer_first/、binary_review/、fact_review/ 保留调试记录。历史版本依次为 7290f2d、214202f、bace85c、6d379cb，对应版本的实验当时都存放在各自命名的目录或 results 中。复算历史数据须使用对应版本的代码与数据，默认命令只验证最终版本。

## 资料及 AI 辅助说明

项目使用 Codex 辅助构建程序、整理样例和运行评测。运行时模型为本地 Qwen3 4B。论文采用 ACL Anthology 原版 PDF，署名及 CC BY 4.0 说明见 papers/SOURCES.md。其他参考资料包括 [BM25](https://doi.org/10.1561/1500000019)、[RAG](https://arxiv.org/abs/2005.11401)、[Qwen3 技术报告](https://arxiv.org/abs/2505.09388)、[Ollama 结构化输出](https://docs.ollama.com/capabilities/structured-outputs)、[pypdf](https://github.com/py-pdf/pypdf) 与 [pypdfium2](https://github.com/pypdfium2-team/pypdfium2)。
