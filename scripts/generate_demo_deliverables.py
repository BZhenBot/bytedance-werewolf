#!/usr/bin/env python3
"""Generate defense PPT/PDF materials for the real-LLM demo package."""

from __future__ import annotations

import html
import os
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    Image as PdfImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLES = ROOT / "deliverables"
SCREENSHOTS = ROOT / "ppt" / "screenshots"
GITHUB_URL = "https://github.com/BZhenBot/bytedance-werewolf-develop"

PPTX_PATH = DELIVERABLES / "答辩PPT_多智能体狼人杀_Arena.pptx"
PDF_PATH = DELIVERABLES / "成果展示册_多智能体狼人杀_Arena.pdf"

SLIDE_W = 12192000
SLIDE_H = 6858000


@dataclass(frozen=True)
class SlideSpec:
    title: str
    subtitle: str = ""
    bullets: tuple[str, ...] = ()
    image: str | None = None
    footer: str = "狼人杀 Multi-Agent Arena · 真实 LLM 演示材料"


SLIDES: tuple[SlideSpec, ...] = (
    SlideSpec(
        title="多智能体狼人杀 Arena",
        subtitle="统一 PlayerAgent + AgentHarness 的可运行、可审计、可评测系统",
        bullets=(
            "提交物：答辩 PPT / 成果展示 PDF / 真实 LLM 录屏 / GitHub 链接",
            f"GitHub：{GITHUB_URL}",
            "主展示链路：Live -> Memory -> History -> Reports",
        ),
        image="live_overview.png",
    ),
    SlideSpec(
        title="为什么选择狼人杀",
        subtitle="它是天然的信息不对称多 Agent 博弈任务",
        bullets=(
            "长流程：夜晚技能、白天发言、讨论、投票、胜负裁决",
            "多角色：狼人、预言家、女巫、守卫、猎人、平民目标不同",
            "强约束：公开信息、私有信息、debug 信息必须严格隔离",
            "可验证：日志、History、Reports 可以复盘每一步行为",
        ),
    ),
    SlideSpec(
        title="系统目标",
        subtitle="不是一次性 Demo，而是一套多智能体实验底座",
        bullets=(
            "可运行：GameEngine 驱动完整昼夜流程和胜负裁决",
            "可追踪：Agent 决策、repair、fallback 全链路记录",
            "可复盘：History 支持 public/debug 视角审计",
            "可评测：批量报告、token、费用、fallback 与治理指标聚合",
            "可治理：CI 与 Acceptance 分离，风险不被成功数字覆盖",
        ),
        image="live_excellence_scorecard.png",
    ),
    SlideSpec(
        title="核心架构",
        subtitle="统一运行时 + 角色策略层 + 校验/回退/审计",
        bullets=(
            "GameEngine 负责阶段推进、角色技能和胜负判断",
            "PlayerAgent 是统一门面，所有角色共享同一决策框架",
            "AgentHarness 编排 Observation、Memory、LLM、Parser、Validator、Trace",
            "Reports 将单局日志变成可量化的批量证据",
        ),
    ),
    SlideSpec(
        title="统一 AgentHarness",
        subtitle="避免为每个角色硬编码一套 Agent",
        bullets=(
            "角色差异收敛到 role policy、prompt 约束和 observation 上下文",
            "通用链路统一处理 LLM 输出解析、动作修复、fallback 和审计",
            "新增角色或治理规则时，不需要重写完整 Agent 流程",
        ),
    ),
    SlideSpec(
        title="信息隔离与可审计",
        subtitle="public / player / debug 三种视角对应不同可见性边界",
        bullets=(
            "public 只展示普通观战时间线，不暴露身份和私有决策",
            "debug 用于开发和复盘，展示完整决策链与审计事件",
            "同一局数据按 visibility 过滤，避免 private/debug 混入 public",
        ),
        image="history_public_overview.png",
    ),
    SlideSpec(
        title="History Debug 审计视角",
        subtitle="系统不是黑盒，每一步行为都能追溯",
        bullets=(
            "展示 Agent 决策、事件流和调试信息",
            "用于定位信息泄露、无效动作、fallback 触发原因",
            "支撑答辩中“为什么这么做”的追问",
        ),
        image="history_debug_timeline.png",
    ),
    SlideSpec(
        title="Memory 与真实 LLM 治理",
        subtitle="记忆能力进入覆盖率和来源证明检查",
        bullets=(
            "20 Agent 覆盖矩阵用于衡量跨局记忆是否达到标准",
            "真实 LLM memory 补齐通过 runbook 执行，不在页面自动触发",
            "调度覆盖与真实来源证明分开审计",
        ),
        image="memory_coverage_matrix.png",
    ),
    SlideSpec(
        title="实际演示：真实 LLM 新开局录屏",
        subtitle="录屏证明系统确实调用真实模型完成 Agent 行动",
        bullets=(
            "推荐命令：python scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608",
            "--use-real-llm 表示不是 FakeLLM；max-days=2 用于控制录屏时长和成本",
            "录屏只展示 Key 已配置、模型名和 base url，不展示完整 API Key",
            "完整批量证据仍由 Reports 和已有 batch 报告支撑",
        ),
        image="memory_command_detail.png",
    ),
    SlideSpec(
        title="Reports：验收与风险透明",
        subtitle="不把未闭环项包装成全部完成",
        bullets=(
            "CI 证明工程质量，Acceptance 证明真实答辩证据",
            "Reports 显示主报告、runtime attestation、memory truth audit",
            "当前风险项需要如实说明：真实 runtime 证明和信息隔离样本仍需收口",
        ),
        image="reports_acceptance_overview.png",
    ),
    SlideSpec(
        title="Runtime Attestation",
        subtitle="真实 LLM 报告必须证明运行来源",
        bullets=(
            "报告进入正式验收，不只看 metrics，还看 runtime attestation",
            "缺少真实 Key 或真实运行证明时，应 fail-fast，而不是伪装成真实结果",
            "单局录屏证明运行能力，批量报告证明实验证据链",
        ),
        image="reports_runtime_attestation.png",
    ),
    SlideSpec(
        title="总结与提交物",
        subtitle="多 Agent 运行、追踪、复盘、评测、治理闭环已经形成",
        bullets=(
            "答辩 PPT：解释问题、架构、核心设计和演示口径",
            "成果展示 PDF：图文方式沉淀项目成果和运行证据",
            "真实 LLM 录屏：展示真实模型新开局过程",
            f"项目提交物：{GITHUB_URL}",
        ),
        image="reports_memory_truth_audit.png",
    ),
)


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def emu(inches: float) -> int:
    return int(inches * 914400)


def ensure_dirs() -> None:
    DELIVERABLES.mkdir(parents=True, exist_ok=True)
    (DELIVERABLES / "recording_artifacts").mkdir(parents=True, exist_ok=True)


def text_shape(idx: int, x: int, y: int, cx: int, cy: int, paragraphs: Iterable[str], font_size: int = 2400, bold: bool = False) -> str:
    runs = []
    for paragraph in paragraphs:
        runs.append(
            f"""
            <a:p>
              <a:r>
                <a:rPr lang="zh-CN" sz="{font_size}" b="{1 if bold else 0}">
                  <a:solidFill><a:srgbClr val="F8FAFC"/></a:solidFill>
                  <a:latin typeface="Microsoft YaHei"/>
                  <a:ea typeface="Microsoft YaHei"/>
                </a:rPr>
                <a:t>{esc(paragraph)}</a:t>
              </a:r>
              <a:endParaRPr lang="zh-CN" sz="{font_size}"/>
            </a:p>
            """
        )
    return f"""
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="{idx}" name="TextBox {idx}"/>
          <p:cNvSpPr txBox="1"/>
          <p:nvPr/>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
          <a:noFill/>
          <a:ln><a:noFill/></a:ln>
        </p:spPr>
        <p:txBody>
          <a:bodyPr wrap="square" anchor="t"/>
          <a:lstStyle/>
          {''.join(runs)}
        </p:txBody>
      </p:sp>
    """


def image_shape(idx: int, rel_id: str, x: int, y: int, cx: int, cy: int) -> str:
    return f"""
      <p:pic>
        <p:nvPicPr>
          <p:cNvPr id="{idx}" name="Screenshot {idx}"/>
          <p:cNvPicPr/>
          <p:nvPr/>
        </p:nvPicPr>
        <p:blipFill>
          <a:blip r:embed="{rel_id}"/>
          <a:stretch><a:fillRect/></a:stretch>
        </p:blipFill>
        <p:spPr>
          <a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
      </p:pic>
    """


def slide_xml(slide: SlideSpec, slide_no: int, has_image: bool) -> str:
    shapes = [
        text_shape(2, emu(0.55), emu(0.35), emu(12.2), emu(0.6), [slide.title], 3200, True),
    ]
    if slide.subtitle:
        shapes.append(text_shape(3, emu(0.58), emu(0.92), emu(11.8), emu(0.42), [slide.subtitle], 1500, False))

    if has_image:
        bullet_x, bullet_w = emu(0.7), emu(5.35)
        image_x, image_w = emu(6.25), emu(6.1)
        image_y, image_h = emu(1.55), emu(4.95)
        shapes.append(image_shape(4, "rId2", image_x, image_y, image_w, image_h))
    else:
        bullet_x, bullet_w = emu(1.05), emu(11.0)

    bullet_lines = [f"• {line}" for line in slide.bullets]
    shapes.append(text_shape(5, bullet_x, emu(1.65), bullet_w, emu(4.7), bullet_lines, 1650, False))
    shapes.append(text_shape(6, emu(0.6), emu(6.72), emu(9.5), emu(0.25), [slide.footer], 850, False))
    shapes.append(text_shape(7, emu(11.75), emu(6.72), emu(0.8), emu(0.25), [str(slide_no)], 850, False))

    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg>
      <p:bgPr>
        <a:solidFill><a:srgbClr val="111827"/></a:solidFill>
        <a:effectLst/>
      </p:bgPr>
    </p:bg>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/><a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      {''.join(shapes)}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>
"""


def rels_xml(image_target: str | None = None) -> str:
    rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
    ]
    if image_target:
        rels.append(
            f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{image_target}"/>'
        )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {''.join(rels)}
</Relationships>
"""


def make_pptx() -> None:
    media_entries: list[tuple[Path, str]] = []
    slide_entries: list[tuple[str, str, str]] = []

    for idx, slide in enumerate(SLIDES, 1):
        image_target = None
        if slide.image:
            image_path = SCREENSHOTS / slide.image
            if image_path.exists():
                media_name = f"image{idx}{image_path.suffix.lower()}"
                media_entries.append((image_path, f"ppt/media/{media_name}"))
                image_target = f"../media/{media_name}"
        slide_entries.append(
            (
                f"ppt/slides/slide{idx}.xml",
                slide_xml(slide, idx, image_target is not None),
                rels_xml(image_target),
            )
        )

    overrides = [
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Default Extension="png" ContentType="image/png"/>',
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
    ]
    overrides.extend(
        f'<Override PartName="/ppt/slides/slide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for idx in range(1, len(SLIDES) + 1)
    )

    slide_ids = "".join(
        f'<p:sldId id="{256 + idx}" r:id="rId{idx}"/>' for idx in range(1, len(SLIDES) + 1)
    )
    pres_rels = "".join(
        f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx}.xml"/>'
        for idx in range(1, len(SLIDES) + 1)
    )
    pres_rels += '<Relationship Id="rId100" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'

    with zipfile.ZipFile(PPTX_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{''.join(overrides)}</Types>""")
        zf.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
</Relationships>""")
        zf.writestr("ppt/presentation.xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId101"/></p:sldMasterIdLst>
  <p:sldIdLst>{slide_ids}</p:sldIdLst>
  <p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}" type="screen16x9"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>""")
        zf.writestr("ppt/_rels/presentation.xml.rels", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {pres_rels}
  <Relationship Id="rId101" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
</Relationships>""")
        zf.writestr("ppt/slideMasters/slideMaster1.xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
  <p:clrMap accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst>
</p:sldMaster>""")
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
</Relationships>""")
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">
  <p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
</p:sldLayout>""")
        zf.writestr("ppt/theme/theme1.xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="WerewolfArena">
  <a:themeElements>
    <a:clrScheme name="WerewolfArena"><a:dk1><a:srgbClr val="111827"/></a:dk1><a:lt1><a:srgbClr val="F8FAFC"/></a:lt1><a:dk2><a:srgbClr val="1F2937"/></a:dk2><a:lt2><a:srgbClr val="E5E7EB"/></a:lt2><a:accent1><a:srgbClr val="38BDF8"/></a:accent1><a:accent2><a:srgbClr val="F97316"/></a:accent2><a:accent3><a:srgbClr val="22C55E"/></a:accent3><a:accent4><a:srgbClr val="A855F7"/></a:accent4><a:accent5><a:srgbClr val="F43F5E"/></a:accent5><a:accent6><a:srgbClr val="14B8A6"/></a:accent6><a:hlink><a:srgbClr val="38BDF8"/></a:hlink><a:folHlink><a:srgbClr val="94A3B8"/></a:folHlink></a:clrScheme>
    <a:fontScheme name="WerewolfArena"><a:majorFont><a:latin typeface="Arial"/><a:ea typeface="Microsoft YaHei"/></a:majorFont><a:minorFont><a:latin typeface="Arial"/><a:ea typeface="Microsoft YaHei"/></a:minorFont></a:fontScheme>
    <a:fmtScheme name="WerewolfArena"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>
  </a:themeElements>
</a:theme>""")
        for idx, (slide_path, xml, rels) in enumerate(slide_entries, 1):
            zf.writestr(slide_path, xml)
            zf.writestr(f"ppt/slides/_rels/slide{idx}.xml.rels", rels)
        written = set()
        for source, target in media_entries:
            if target not in written:
                zf.write(source, target)
                written.add(target)


def register_pdf_font() -> str:
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        return "STSong-Light"
    except Exception:
        return "Helvetica"


def add_screenshot_story(story: list, filename: str, max_width: float, max_height: float) -> None:
    path = SCREENSHOTS / filename
    if not path.exists():
        return
    with Image.open(path) as img:
        w, h = img.size
    ratio = min(max_width / w, max_height / h)
    story.append(PdfImage(str(path), width=w * ratio, height=h * ratio))


def make_pdf() -> None:
    font_name = register_pdf_font()
    styles = {
        "title": ParagraphStyle("title", fontName=font_name, fontSize=24, leading=32, textColor=colors.HexColor("#111827"), spaceAfter=16),
        "h1": ParagraphStyle("h1", fontName=font_name, fontSize=18, leading=24, textColor=colors.HexColor("#111827"), spaceAfter=10),
        "body": ParagraphStyle("body", fontName=font_name, fontSize=10.5, leading=17, textColor=colors.HexColor("#1F2937"), spaceAfter=7),
        "small": ParagraphStyle("small", fontName=font_name, fontSize=8.5, leading=13, textColor=colors.HexColor("#4B5563"), spaceAfter=5),
    }

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=landscape(A4),
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.0 * cm,
    )
    story: list = []

    def page(title: str, paragraphs: Iterable[str], image: str | None = None) -> None:
        if story:
            story.append(PageBreak())
        story.append(Paragraph(title, styles["title"]))
        for text in paragraphs:
            story.append(Paragraph(text, styles["body"]))
        if image:
            story.append(Spacer(1, 0.25 * cm))
            add_screenshot_story(story, image, 23.5 * cm, 10.8 * cm)

    page(
        "多智能体狼人杀 Arena 成果展示册",
        (
            "本项目构建了一套基于 LLM 的多智能体狼人杀实验系统，核心不是一次性跑通游戏，而是形成运行、追踪、复盘、评测、治理闭环。",
            f"项目提交物：<link href=\"{GITHUB_URL}\">{GITHUB_URL}</link>",
            "成果材料包括：答辩 PPT、图文成果册 PDF、真实 LLM 新开局录屏与录屏执行脚本。",
        ),
        "live_overview.png",
    )
    page(
        "项目目标与场景价值",
        (
            "狼人杀天然包含隐藏身份、语言博弈、阵营协作、欺骗识别、长流程状态和严格信息隔离，适合作为多 Agent 系统的综合验证场景。",
            "系统目标被定义为五个关键词：可运行、可追踪、可复盘、可评测、可治理。",
        ),
    )
    page(
        "总体架构与统一 Harness",
        (
            "后端由 GameEngine、AgentHarness、Memory、Review、Reports 组成；前端提供 Live、History、Memory、Reports 四个工作区。",
            "所有角色共享统一 PlayerAgent 与 AgentHarness。角色差异主要由 role policy、prompt 约束和 observation 上下文表达，避免为每个角色硬编码独立 Agent。",
        ),
        "live_excellence_scorecard.png",
    )
    page(
        "信息隔离与 History 审计",
        (
            "系统区分 public、player、debug 三种视角。public 只展示普通观战时间线，debug 才展示完整决策链和私有审计事件。",
            "这一设计用于证明系统不是黑盒，也避免 private/debug 信息进入普通 public timeline。",
        ),
        "history_debug_timeline.png",
    )
    page(
        "Memory 与真实 LLM 治理",
        (
            "Memory 页面展示 20 Agent 覆盖矩阵和真实 LLM runbook。真实 LLM memory 补齐不会被前端自动执行，而是通过人工确认后的命令完成。",
            "系统区分调度覆盖和真实来源证明，避免把计划覆盖误认为真实证据闭环。",
        ),
        "memory_coverage_matrix.png",
    )
    page(
        "真实演示说明",
        (
            "实际演示采用预录视频：deliverables/真实LLM演示_多智能体狼人杀_Arena.mp4。",
            "推荐录制命令：先执行 cd backend，再执行 python scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608。",
            "--use-real-llm 证明本次不是 FakeLLM；max-days=2 用于控制录屏时长和 API 成本，不代表系统只支持 2 天。",
            "录屏只展示 Key 已配置、模型名和 base url，不展示完整 API Key。",
        ),
        "memory_command_detail.png",
    )
    page(
        "Reports 与验收口径",
        (
            "Reports 页聚合主报告、runtime attestation、memory truth audit 和 acceptance 状态。CI 与 Acceptance 分离展示，避免用工程通过掩盖真实证据未闭环。",
            "当前材料应如实说明风险：单局录屏证明真实运行能力，完整批量实验仍以 Reports 和 batch 报告作为证据链。",
        ),
        "reports_acceptance_overview.png",
    )
    page(
        "交付物清单",
        (
            "答辩 PPT：deliverables/答辩PPT_多智能体狼人杀_Arena.pptx。",
            "成果展示 PDF：deliverables/成果展示册_多智能体狼人杀_Arena.pdf。",
            "录屏脚本：scripts/record_real_llm_demo.sh。",
            "录屏检查清单：deliverables/真实LLM录屏_检查清单.md。",
            f"GitHub：<link href=\"{GITHUB_URL}\">{GITHUB_URL}</link>",
        ),
        "reports_runtime_attestation.png",
    )

    doc.build(story)


def write_text_deliverables() -> None:
    readme = DELIVERABLES / "README.md"
    readme.write_text(
        f"""# 实际演示成果材料

## 交付物

- 答辩 PPT：`答辩PPT_多智能体狼人杀_Arena.pptx`
- 成果展示 PDF：`成果展示册_多智能体狼人杀_Arena.pdf`
- 录屏目标文件：`真实LLM演示_多智能体狼人杀_Arena.mp4`
- 录屏检查清单：`真实LLM录屏_检查清单.md`
- 真实 LLM 录制脚本：`../scripts/record_real_llm_demo.sh`
- GitHub：{GITHUB_URL}

## 演示口径

真实 LLM 单局录屏用于证明系统具备真实模型调用和新开局运行能力；完整批量实验和验收口径仍以 Reports 页面、batch 报告和 Acceptance 状态为准。

## 安全边界

- 不在 PPT、PDF、录屏画面或 GitHub 中展示完整 API Key。
- 真实 LLM 录制会调用外部 API、产生费用并写入本地日志/报告。
- 执行 `scripts/record_real_llm_demo.sh` 前必须设置 `CONFIRM_REAL_LLM_DEMO=yes`。
""",
        encoding="utf-8",
    )

    checklist = DELIVERABLES / "真实LLM录屏_检查清单.md"
    checklist.write_text(
        """# 真实 LLM 录屏检查清单

## 录屏前

- [ ] `backend/.env` 已配置真实 LLM。
- [ ] 终端不会显示完整 API Key。
- [ ] 录屏分辨率 1080p 或更高，终端字号足够大。
- [ ] 确认可接受外部 API 调用、费用和本地写入。

## 推荐命令

```bash
CONFIRM_REAL_LLM_DEMO=yes scripts/record_real_llm_demo.sh
```

脚本内部执行：

```bash
cd backend
python scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608
```

## 录屏内容

1. 展示项目目录与 GitHub 链接。
2. 展示真实 LLM 配置检查结果：只显示已配置、模型名、base url。
3. 执行真实 LLM 单局命令。
4. 展示角色行动、发言、投票、token 统计、费用估算。
5. 打开前端展示 `Live / History / Memory / Reports`。
6. 在 `History` 展示真实局记录或已有历史局。
7. 在 `Reports` 展示批量报告、Acceptance、Runtime Attestation 风险口径。

## 答辩口径

- 单局录屏证明真实运行能力。
- Reports 和 batch 报告证明批量证据链。
- 不声称 Acceptance 已完全通过。
- 不把 `max-days=2` 说成系统能力上限。
""",
        encoding="utf-8",
    )


def write_record_script() -> None:
    script = ROOT / "scripts" / "record_real_llm_demo.sh"
    script.write_text(
        """#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
ARTIFACT_DIR="$ROOT_DIR/deliverables/recording_artifacts"
mkdir -p "$ARTIFACT_DIR"

if [[ "${CONFIRM_REAL_LLM_DEMO:-}" != "yes" ]]; then
  cat <<'WARN'
⚠️ Dangerous Operation Detected
Operation Type: Real LLM demo execution
Impact Scope: Calls external LLM API, may generate provider charges, and writes local logs/reports/memory artifacts
Risk Assessment: API usage may cost money; generated runtime files may change local DB/log/report state

Please confirm by re-running with:
CONFIRM_REAL_LLM_DEMO=yes scripts/record_real_llm_demo.sh
WARN
  exit 1
fi

cd "$BACKEND_DIR"

echo "== Project =="
echo "$ROOT_DIR"
echo "GitHub: https://github.com/BZhenBot/bytedance-werewolf-develop"

echo
echo "== Real LLM config check =="
python - <<'PY'
import os
from pathlib import Path

env_path = Path(".env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())

api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
base_url = os.environ.get("LLM_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or os.environ.get("DEEPSEEK_BASE_URL") or "(default)"
model = os.environ.get("LLM_MODEL") or os.environ.get("OPENAI_MODEL") or os.environ.get("DEEPSEEK_MODEL") or "(default)"

print("API Key:", "已配置" if api_key else "未配置")
print("Base URL:", base_url)
print("Model:", model)
if not api_key:
    raise SystemExit("未检测到真实 LLM API Key，停止执行。")
PY

timestamp="$(date +%Y%m%d_%H%M%S)"
log_file="$ARTIFACT_DIR/real_llm_demo_${timestamp}.log"

echo
echo "== Running real LLM single game =="
echo "Command: python scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608"
python scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608 | tee "$log_file"

echo
echo "Demo log saved to: $log_file"
echo "Expected video filename: $ROOT_DIR/deliverables/真实LLM演示_多智能体狼人杀_Arena.mp4"
""",
        encoding="utf-8",
    )
    script.chmod(0o755)


def main() -> None:
    ensure_dirs()
    make_pptx()
    make_pdf()
    write_text_deliverables()
    write_record_script()
    print(f"Generated: {PPTX_PATH}")
    print(f"Generated: {PDF_PATH}")
    print(f"Generated: {DELIVERABLES / 'README.md'}")
    print(f"Generated: {DELIVERABLES / '真实LLM录屏_检查清单.md'}")
    print(f"Generated: {ROOT / 'scripts' / 'record_real_llm_demo.sh'}")


if __name__ == "__main__":
    main()
