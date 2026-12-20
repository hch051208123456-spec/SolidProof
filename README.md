# SolidProof

> *Engineering Trust Verification for AI-Generated SketchUp Models*

**AI 越来越会“画”模型，但工程需要知道它画得是否可信。**

当 AI 参与桥梁、钢结构及复杂装配体的 SketchUp 建模时，最大的风险不是造型不美观，而是**表面合理、底层失真**——单件看似闭合，跨段却已脱开；把铺装连续误判为结构接续；把设计留缝和建模漏接混为一谈。

**SolidProof**（技能包名：`sketchup-solid-workflow`）是一套面向 **AI 工程可信度检测** 的规范与只读核验工具。它把工程验收的硬标准引入 AI 工作流，用可复核的几何证据，替工程师回答一个关键问题：**AI 交付的这个模型，到底能不能信？**

## 核心定位

- **检验结果，而非相信表述**：不依赖 AI 的自我总结、渲染截图或局部闭合状态，只依据真实几何与图纸证据给出结论。
- **区分真问题与未知项**：明确分离“通过”、“缺接”、“设计留缝”与“证据不足”。遇到条件缺失、模型异常或依据不全时，直接暴露不确定性，拒绝“假绿灯”。
- **约束 AI 的推理边界**：先确立设计意图与检查路径，再读取实测结果，防止 AI 拿软件里的空间巧合反推设计结论。
- **只读检测，可追溯复核**：无需打开 SketchUp，不改动原始 `.skp` 文件，核验过程与输出结果绑定模型指纹，确保每次结论可独立验证。

## 适用场景

- 审查由 AI Agent 生成、修改或批量装配的 SketchUp 工程模型
- 复核跨段梁格、支座、过渡件与伸缩缝等关键接续位置
- 在模型交付或进入下游工序前，建立可审计的几何验收基线

## 快速开始

### 接入 AI Skill
将 `sketchup-solid-workflow` 目录放入项目的 `.agents/skills/` 目录（或全局技能目录），在新会话中调用：

```text
使用 $sketchup-solid-workflow 只读核查模型接续，按构件和位置报告接口实测值、路径结论及未核项。
```

### 运行环境与文档
工具基于 **Python 3.13**、`numpy` 与 `manifold3d` 构建，支持离线网格检测，以及在 Windows 下通过本机 SketchUp C API 直接读取 `.skp` 文件。详细安装与验收方法见：

- [`SKILL.md`](SKILL.md) — AI 建模纪律与验收规范
- [`references/routes.md`](references/routes.md) — 运行环境、`.skp` 读取与跨段核验说明
- [`references/inspection.md`](references/inspection.md) — 单件与节点检测方法
- [`README_EN.md`](README_EN.md) — English documentation

## 边界说明

本项目专注于 **AI 产出模型的几何可信度检测**，不修改原始模型，也不替代结构承载力计算与专业工程审签。

## License

MIT License
