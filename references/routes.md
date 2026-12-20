# 2.0.0 运行与跨段检查

## 安装与隔离

解压 .skill 或同版 .zip，将含 SKILL.md 的 sketchup-solid-workflow 文件夹放入独立项目的 .agents/skills/。若同名技能已存在，用独立项目验证以保留旧版。新开 Codex 会话，从该项目调用 $sketchup-solid-workflow。需要全局安装时使用本机 Codex 的个人技能目录，先检查是否重名。脚本从本技能根目录执行，输入与输出用绝对路径或相对当前目录的路径。脚本不依赖任何桥梁工程目录。

测试基线为 64 位 CPython 3.13.5、NumPy 2.1.3 和 manifold3d 4.0.0。建议使用 CPython 3.13 x64。若环境有多个 Python，先选定所需的 3.13 解释器。下列命令在 PowerShell 中执行。不要将其他项目的 lib 添加到 PYTHONPATH。

```powershell
$env:PYTHONPATH = $null
$env:PYTHONNOUSERSITE = "1"
$work = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
# 若 py -3.13 未注册，在已能运行 Python 3.13 的终端中使用 python
$python313 = (Get-Command python -CommandType Application | Select-Object -First 1).Source
& $python313 -I -c "import sys; assert sys.version_info[:2] == (3, 13)"
if ($LASTEXITCODE -ne 0) { throw "请将变量 python313 指向 Python 3.13 解释器" }
& $python313 -I -m venv "$work/env"
$py = "$work/env/Scripts/python.exe"
& $py -I -m pip install -r requirements.txt
& $py -I -m pip check
& $py -B -m unittest discover -s scripts -v
& $py -B scripts/solid_check.py references/transition.json --out "$work/transition-result.json"
```

其他系统若有上述依赖的兼容轮子，可用虚拟环境的 bin/python 运行离线几何脚本。本版未验证其他系统的 SKP 读取。JSON 保存为 UTF-8。输出文件必须为新文件。命令行返回 0 表示已执行的检查通过，返回 1 或其他非零值需检查报告或异常。工具不会在模型中创建、删除或调整构件。

## 两种输入

**世界坐标网格**　参考 [测量方法](inspection.md) 及 [跨段样件](transition.json)。实体数据、接口和路径可写入同一个 JSON。样件 beam 路径通过，两个接触面均为 12000 mm²。surface 符合 20 mm 留缝，connected 为 false。

**直接读取 SKP**　需要 Windows x64、匹配的 64 位 Python 和本地可信 SketchUp C API 及其相邻依赖 DLL。已测试 SketchUp Pro 2021 所附 SketchUpAPI.dll。只使用能打开目标 SKP 版本的库。无需运行 SketchUp 或启用 Ruby。文件过新、DLL 缺失、读取失败、缺图或仅有截图时，明确报告限制。可另检用户提供的世界坐标网格，不能把它写成 SKP 回读结果。

```powershell
# 事先将 $file 和 $install 设为本机 SKP 文件和含 SketchUpAPI.dll 的目录
& $py -B scripts/skp_edges.py $file --install $install --out "$work/edges.json"
& $py -B scripts/skp_extract.py $file --install $install --out "$work/meshes.json"
# 阅读输出的 sha256、parts 中的层级 path 和实例 id，再编写 plan.json
& $py -B scripts/solid_check.py "$work/meshes.json" --plan "$work/plan.json" --out "$work/checks.json"
```

大模型可增加 --include 正则表达式筛选层级，或多次传 --zone xmin ymin zmin xmax ymax zmax 初筛实际世界顶点外包。筛选不能替代测量，排查缺少中间件时应纳入所有可能覆盖该区域的构件。抽取器递归组合群组与组件变换，将英寸转为毫米，镜像时翻转三角形。包括隐藏的面，不导出线和标注。每一组同层散面为一个候选体。若 SDK 在一条边上给出共线三角形，只在内存中沿原顶点剖分邻接三角形，记录 sdk_subdivisions。未消除的退化、开口或非流形须人工复核，不补实体。大型文件建议留够内存与临时空间，抽取结果可包含完整工程几何，留在本地。

plan.json 仅含 sha256、interfaces、routes。sha256 必须与抽取结果一致。实例 id 仅对本次读取有效，模型变化后重取并核对实例映射。对大量分组可用脚本按图纸和路径生成明确的实例对与局部窗口，抽验选中的 ID。切勿根据相似名称自行认定连接。

## 定义关系

每个接口给唯一 id、两个不同实例 a 与 b、世界坐标 window_mm 六个边界、intent、非空 evidence 和可选位置 position。明确证据来自原图、建模约定还是待验证假设。窗口须覆盖两侧真实端部，避免截入同一构件的其他接触点。有意的不同窗口应分别编号。

|intent|需要的额外条件|判定|
|---|---|---|
|joint|非负 max_gap_mm 和正 min_area_mm2|局部净距超限判缺接。内部不相交时以并合前后表面积差的一半计算共面接触面积。面积不足时不接通，体积穿插需另核|
|lap|正 min_mm3|交叠体积达到下限才接通|
|clearance|range_mm 的正下限与上限|要求有设计依据且净距在范围内。计设计留缝，始终不连通，超界需复核|
|unknown|无|记录量测，判证据不足|

面接触法适合共面贴合。脚本以 1e-6 mm³ 作为微小残余交叠界限，超过时直接面接触待核。净距大于 1e-7 mm 时不算接触面积。曲面或小正间隙用局部试移、剖面及图示公差另证。结果字段 gap_mm 为局部三维最短净距，overlap_mm3 是交叠体积，area_mm2 为可适用时的接触面积。空值表示未测得或不适用。证据为空、窗口截空、构件缺失、独立体不唯一均不能通过。

每条 route 给 id、start、end 和顺序排列的 links 接口编号。沿真实构件逐段走一遍。对同一端有多条候选路径时分别列出，禁止将钢横梁的一处接触与另一构件的无关接触拼接。路径中不得重复构件，若过渡件由互不连接的多个实体组成，拆成独立 ID 检查。已知任一必要边缺接即阻断路径，待核边另列于 unresolved。路径不完整时判证据不足。仅全部必要边通过且首尾正确时 connected 才为 true。无 routes 时 route_scope 为 not_checked。顶层 ok 只反映给定断言。即使为 true 也可能含设计留缝。

这些判据用于几何核验，不推导焊接、摩擦、预应力传递或承载力。明确报告已查路径、刻意排除的路径以及需要设计方确认的部分。
