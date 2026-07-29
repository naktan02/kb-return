"""앱과 같은 메시지·색상으로 발표자료, PDF, 카드뉴스를 재생성한다.

생성 산출물은 수동 편집본이 아니라 이 스크립트를 단일 원천으로 삼는다. 실행 환경의
KB 전용 WOFF를 읽거나 복사하지 않고, 배포 가능한 시스템 글꼴만 사용한다.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
# 입력 자산과 출력 디렉터리를 저장소 루트 기준으로 고정해 실행 위치가 달라도
# 다른 프로젝트 파일을 덮어쓰지 않게 한다.
ARTIFACTS = ROOT / "artifacts"
PDF_OUTPUT = ROOT / "output" / "pdf"
SHOT_DIR = ROOT / "output" / "playwright" / "mobile"
CARD_DIR = ROOT / "frontend" / "public" / "cards"
BRAND_DIR = ROOT / "frontend" / "public" / "brand"
LIVE_URL = "https://kbreturn-aichallenge-demo.825722.xyz/"

KB_YELLOW = "FFBC00"
KB_YELLOW_PALE = "FFE899"
CHARCOAL = "262626"
IVORY = "F7F5EF"
WARM_GRAY = "8A8175"
GREEN = "007A55"
WHITE = "FFFFFF"
PPT_FONT = "Malgun Gothic"

FONT_REGULAR = Path("C:/Windows/Fonts/malgun.ttf")
FONT_BOLD = Path("C:/Windows/Fonts/malgunbd.ttf")

SLIDES = [
    (
        "놓친 혜택은 확인하고,\n다음 결제는 더 똑똑하게.",
        "승인 원장·정책 기준시점·혜택 한도를 연결하는 KB Benefit Intelligence",
        ["KB AI Challenge 2026", "KB Re:Turn"],
    ),
    (
        "혜택이 있어도\n고객은 놓칩니다.",
        "카드 혜택은 실적·한도·제외조건·결제수단에 흩어져 있어 결제 순간의 최선 선택으로 이어지지 않습니다.",
        ["문제 정의", "결제 후 후회", "복잡한 정책"],
    ),
    (
        "한 건의 승인을\n거래시점 정책과 비교",
        "실제 수혜액을 원장값으로 보존하고, 거래시점 정책·실적·잔여 한도로 정합성 차이를 확정합니다.",
        ["실제 혜택 0원", "KB 적용 가능 혜택 2,000원", "놓친 혜택 +2,000원"],
    ),
    (
        "한 번에 이어지는\n모바일 고객 여정",
        "살펴보기 → 로그인 → 리플레이 → 월간 누적 → 지도 → 소비 코치 → 발급하러 가기",
        ["한 화면 한 행동", "실제 카드 이미지", "굵은 숫자 계층"],
    ),
    (
        "30종을 마케팅 문구가 아닌\n검증 가능한 혜택 규칙으로 모델링",
        "신용 20종·체크 10종의 실적, 한도, 횟수, 제외조건, KB Pay, 선택팩, 연회비, 정책 기준시점을 버전 관리합니다.",
        ["정책 30종", "결정론 계산", "공식 출처 추적"],
    ),
    (
        "AI는 맥락을 고르고,\n원장은 금액을 확정합니다.",
        "로컬 컨텍스트 모델이 취향·시간대·다양성을 추론하고 LLM 연결 시 strict JSON Schema로 강화합니다.\n카드·금액·혜택은 규칙 엔진이 확정하고 모든 선택 버전을 감사 원장에 남깁니다.",
        ["4 AI scenario bots", "Hybrid context model", "Audited inference"],
    ),
    (
        "금융권 정합성 언어로\n끝까지 추적합니다.",
        "승인·취소·정정·원승인, Inbox 멱등성, Outbox, 계산원장 버전, 정합성 차이, 재처리, 마감까지 업무 상태를 보존합니다.",
        ["append-only", "at-least-once", "exactly-once outcome"],
    ),
    (
        "같은 입력과 정책이면\n항상 같은 계산 해시",
        "정책 버전, 적용·미적용 규칙, 한도 전후값, 실적 부족액, 입력·출력 해시와 공식 출처를 고객과 운영자가 함께 확인합니다.",
        ["설명 가능성", "감사 가능성", "재현 가능성"],
    ),
    (
        "한국조폐공사 공공데이터를\n지도 추천에 연결",
        "지역사랑상품권 카드 가맹점 기본정보를 정규화·마스킹·출처 추적하고, 매장별 보유 KB카드의 잔여 한도를 반영합니다.",
        ["공공데이터포털 REST", "PostGIS", "NAVER Maps API"],
    ),
    (
        "추가 소비를 만들지 않는\n혜택 소진 네비게이션",
        "전월실적과 혜택한도의 남은 양을 보여주고, 고객이 입력한 예정 지출 안에서만 카드와 금액을 배분합니다.",
        ["다음 실적 구간", "보유 카드 우선", "카드별 이용 현황"],
    ),
    (
        "다섯 스타프렌즈가\n금융습관을 함께 코칭",
        "키키는 행동, 아거는 탐색, 비비는 배려, 라무는 긍정, 콜리는 성장을 맡아 혜택 상태에 따라 움직이고 반응합니다.",
        ["역할 기반 캐릭터", "상태 반응 모션", "동년배 백분위"],
    ),
    (
        "모듈러 모놀리스로\n빠르고 안전하게 출시",
        "Next.js · FastAPI · PostgreSQL/PostGIS · Redis · Nginx를 Docker로 격리하고, RLS·HMAC·보안 헤더·헬스체크를 적용합니다.",
        ["Web", "API + Worker", "Ledger + Cache"],
    ),
    (
        "평가 기준 100점을\n구현 장면으로 증명",
        "문제 정의 15 · 활용 가능성 15 · 창의성/효과 20 · 기술 적정성 20 · 계획 구체성 15 · 실현 가능성 15",
        ["143 backend tests", "8 frontend tests", "Playwright E2E"],
    ),
    (
        "놓친 혜택을 확인하고\n다음 선택을 바꿉니다.",
        "지금 모바일 실서비스에서 KB Re:Turn의 핵심 흐름을 살펴보세요.",
        ["kbreturn-aichallenge-demo.825722.xyz", "KB AI Challenge 2026"],
    ),
]


def ensure_dirs() -> None:
    """생성물 디렉터리만 만들고 기존 제출 파일은 먼저 지우지 않는다."""

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    PDF_OUTPUT.mkdir(parents=True, exist_ok=True)


def rgb(hex_value: str) -> RGBColor:
    """공통 6자리 HEX를 python-pptx 색상 객체로 바꾼다."""

    return RGBColor.from_string(hex_value)


def add_rect(slide, x, y, w, h, fill: str, radius: bool = False):
    """테두리 없는 브랜드 면을 만들고 후속 텍스트 배치에 반환한다."""

    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    shape.line.fill.background()
    return shape


def add_text(
    slide,
    text: str,
    x,
    y,
    w,
    h,
    size: int,
    color: str,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
):
    """슬라이드 텍스트 상자의 글꼴·굵기·정렬을 일관되게 적용한다."""

    box = slide.shapes.add_textbox(x, y, w, h)
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.space_after = Pt(0)
    run = paragraph.add_run()
    run.text = text
    run.font.name = PPT_FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    return box


def crop_to_ratio(path: Path, ratio: float) -> Path:
    """화면 캡처를 늘이지 않고 중앙 기준 목표 비율로 잘라 임시 파일에 둔다."""

    image = Image.open(path).convert("RGB")
    width, height = image.size
    current = width / height
    if current > ratio:
        new_width = int(height * ratio)
        left = (width - new_width) // 2
        crop = image.crop((left, 0, left + new_width, height))
    else:
        new_height = int(width / ratio)
        top = max(0, (height - new_height) // 2)
        crop = image.crop((0, top, width, top + new_height))
    out = ARTIFACTS / f"_crop_{path.stem}.jpg"
    crop.save(out, quality=92)
    return out


def build_qr() -> Path:
    """실서비스 URL을 가리키는 고대비 QR 이미지를 생성한다."""

    qr = qrcode.QRCode(version=None, box_size=10, border=1)
    qr.add_data(LIVE_URL)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#262626", back_color="#FFBC00").convert("RGB")
    path = ARTIFACTS / "_live_qr.png"
    image.save(path)
    return path


def add_slide_footer(slide, number: int, dark: bool) -> None:
    """모든 발표 슬라이드에 저작권과 페이지 번호를 같은 위치에 넣는다."""

    color = WHITE if dark else CHARCOAL
    add_text(slide, "KB Re:Turn · KB AI Challenge 2026", Inches(0.62), Inches(7.12), Inches(4.8), Inches(0.22), 8, color, True)
    add_text(slide, f"{number:02d}", Inches(12.25), Inches(7.12), Inches(0.45), Inches(0.22), 8, color, True, PP_ALIGN.RIGHT)


def build_ppt() -> Path:
    """SLIDES 원고와 실제 앱 캡처로 16:9 발표자료를 만든다."""

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    qr_path = build_qr()
    screenshots = {
        2: SHOT_DIR / "replay-card-mobile.png",
        3: SHOT_DIR / "scenario-login-mobile.png",
        4: SHOT_DIR / "cards-mobile.png",
        8: SHOT_DIR / "map-mobile.png",
        9: SHOT_DIR / "navigator-mobile.png",
        10: SHOT_DIR / "report-mobile.png",
    }
    cards = [
        CARD_DIR / "KB-NORI2-KBPAY.png",
        CARD_DIR / "KB-ALL.png",
        CARD_DIR / "KB-MY-WESH.png",
    ]
    for idx, (title, subtitle, tags) in enumerate(SLIDES):
        slide = prs.slides.add_slide(blank)
        dark = idx in {5, 6, 7, 11}
        bg = CHARCOAL if dark else (KB_YELLOW if idx in {0, 13} else IVORY)
        add_rect(slide, 0, 0, prs.slide_width, prs.slide_height, bg)

        if idx == 0:
            add_text(slide, "KB AI Challenge 2026", Inches(0.72), Inches(0.55), Inches(4.0), Inches(0.35), 12, CHARCOAL, True)
            add_text(slide, "KB Re:Turn", Inches(0.72), Inches(1.05), Inches(5.5), Inches(0.65), 34, CHARCOAL, True)
            add_text(slide, title, Inches(0.72), Inches(1.82), Inches(7.2), Inches(2.25), 39, CHARCOAL, True)
            add_text(slide, subtitle, Inches(0.76), Inches(4.35), Inches(6.45), Inches(1.0), 15, CHARCOAL)
            for i, card in enumerate(cards):
                if card.exists():
                    slide.shapes.add_picture(str(card), Inches(8.0 + i * 0.95), Inches(1.35 + i * 1.25), width=Inches(3.55))
            bibi = BRAND_DIR / "starfriends-bibi.png"
            if bibi.exists():
                slide.shapes.add_picture(str(bibi), Inches(10.85), Inches(4.95), width=Inches(1.5))
        elif idx == 13:
            add_text(slide, "KB Re:Turn", Inches(0.72), Inches(0.6), Inches(4), Inches(0.5), 18, CHARCOAL, True)
            add_text(slide, title, Inches(0.72), Inches(1.35), Inches(7.4), Inches(2.0), 42, CHARCOAL, True)
            add_text(slide, subtitle, Inches(0.76), Inches(3.55), Inches(6.7), Inches(0.75), 16, CHARCOAL)
            slide.shapes.add_picture(str(qr_path), Inches(9.1), Inches(1.3), width=Inches(2.75), height=Inches(2.75))
            add_text(slide, LIVE_URL.replace("https://", ""), Inches(8.3), Inches(4.25), Inches(4.3), Inches(0.5), 16, CHARCOAL, True, PP_ALIGN.CENTER)
            add_rect(slide, Inches(8.85), Inches(5.02), Inches(3.2), Inches(0.64), CHARCOAL, True)
            add_text(slide, "살펴보러 가기", Inches(8.85), Inches(5.05), Inches(3.2), Inches(0.6), 15, WHITE, True, PP_ALIGN.CENTER)
        else:
            ink = WHITE if dark else CHARCOAL
            muted = "C6C0B7" if dark else WARM_GRAY
            accent = KB_YELLOW if dark else GREEN
            add_text(slide, f"{idx:02d} / INSIGHT", Inches(0.72), Inches(0.45), Inches(3.2), Inches(0.3), 10, accent, True)
            add_text(slide, title, Inches(0.72), Inches(0.95), Inches(6.6), Inches(1.45), 31, ink, True)
            add_text(slide, subtitle, Inches(0.76), Inches(2.58), Inches(5.95), Inches(1.1), 13, muted)
            for tag_idx, tag in enumerate(tags):
                y = 4.12 + tag_idx * 0.58
                add_rect(slide, Inches(0.74), Inches(y), Inches(0.12), Inches(0.12), accent, True)
                add_text(slide, tag, Inches(1.02), Inches(y - 0.13), Inches(4.9), Inches(0.38), 13, ink, True)

            shot = screenshots.get(idx)
            if shot and shot.exists():
                crop = crop_to_ratio(shot, 0.56)
                # 실제 기기처럼 보이도록 둥근 검은 섀시, 안쪽 화면, 센서 영역,
                # 홈 인디케이터와 얇은 측면 버튼을 별도 레이어로 그린다.
                add_rect(slide, Inches(8.14), Inches(0.30), Inches(3.56), Inches(6.18), "0A0A0A", True)
                add_rect(slide, Inches(8.08), Inches(1.48), Inches(0.07), Inches(0.58), "171717", True)
                add_rect(slide, Inches(8.08), Inches(2.20), Inches(0.07), Inches(0.82), "171717", True)
                add_rect(slide, Inches(11.69), Inches(1.78), Inches(0.07), Inches(0.94), "171717", True)
                slide.shapes.add_picture(
                    str(crop),
                    Inches(8.32),
                    Inches(0.53),
                    width=Inches(3.2),
                    height=Inches(5.72),
                )
                add_rect(slide, Inches(9.30), Inches(0.59), Inches(1.24), Inches(0.19), "050505", True)
                add_rect(slide, Inches(9.34), Inches(6.32), Inches(1.16), Inches(0.06), "D8D8D8", True)
            elif idx == 5:
                add_text(slide, "RULES\nDECIDE", Inches(8.1), Inches(1.15), Inches(4.2), Inches(1.6), 31, KB_YELLOW, True, PP_ALIGN.CENTER)
                add_text(slide, "↓", Inches(9.7), Inches(2.75), Inches(1), Inches(0.5), 24, WHITE, True, PP_ALIGN.CENTER)
                add_text(slide, "LLM\nEXPLAINS", Inches(8.1), Inches(3.25), Inches(4.2), Inches(1.6), 31, WHITE, True, PP_ALIGN.CENTER)
            elif idx == 6:
                stages = ["RECEIVED", "NORMALIZED", "MATCHED", "CALCULATED", "NOTIFIED"]
                for stage_idx, stage in enumerate(stages):
                    y = 1.05 + stage_idx * 0.95
                    add_rect(slide, Inches(8.0), Inches(y), Inches(3.95), Inches(0.58), KB_YELLOW if stage_idx == 3 else "444444", True)
                    add_text(slide, stage, Inches(8.18), Inches(y + 0.04), Inches(3.55), Inches(0.42), 12, CHARCOAL if stage_idx == 3 else WHITE, True, PP_ALIGN.CENTER)
            elif idx == 7:
                add_text(slide, "INPUT", Inches(8.0), Inches(1.35), Inches(1.5), Inches(0.4), 13, KB_YELLOW, True)
                add_text(slide, "a18f…9c02", Inches(8.0), Inches(1.8), Inches(3.8), Inches(0.7), 24, WHITE, True)
                add_text(slide, "POLICY", Inches(8.0), Inches(3.05), Inches(1.5), Inches(0.4), 13, KB_YELLOW, True)
                add_text(slide, "2026.07.29.1", Inches(8.0), Inches(3.5), Inches(3.8), Inches(0.7), 24, WHITE, True)
                add_text(slide, "RESULT", Inches(8.0), Inches(4.75), Inches(1.5), Inches(0.4), 13, KB_YELLOW, True)
                add_text(slide, "d83e…11af", Inches(8.0), Inches(5.2), Inches(3.8), Inches(0.7), 24, WHITE, True)
            elif idx == 11:
                for box_idx, label in enumerate(["NEXT.JS\nMOBILE WEB", "FASTAPI\nAPI + WORKER", "POSTGIS\nLEDGER", "REDIS\nCACHE"]):
                    x = 7.55 + (box_idx % 2) * 2.5
                    y = 1.3 + (box_idx // 2) * 2.1
                    add_rect(slide, Inches(x), Inches(y), Inches(2.15), Inches(1.45), "3A3A3A", True)
                    add_text(slide, label, Inches(x + 0.12), Inches(y + 0.25), Inches(1.9), Inches(0.9), 12, WHITE, True, PP_ALIGN.CENTER)
        add_slide_footer(slide, idx + 1, dark)

    path = ARTIFACTS / "KB_ReTurn_발표자료.pptx"
    prs.save(path)
    return path


def pdf_text(c: canvas.Canvas, text: str, x: float, y: float, size: float, color: str, bold: bool = False) -> None:
    """PDF에서 한글 등록 글꼴과 브랜드 색상을 적용해 한 줄을 그린다."""

    c.setFillColor(HexColor(f"#{color}"))
    c.setFont("KBPDF-Bold" if bold else "KBPDF", size)
    for line_idx, line in enumerate(text.splitlines()):
        c.drawString(x, y - line_idx * size * 1.18, line)


def build_pdf() -> Path:
    """발표자료와 같은 원고를 공유하는 인쇄용 PDF를 만든다."""

    pdfmetrics.registerFont(TTFont("KBPDF", str(FONT_REGULAR)))
    pdfmetrics.registerFont(TTFont("KBPDF-Bold", str(FONT_BOLD)))
    width, height = landscape((960, 540))
    path = PDF_OUTPUT / "KB_ReTurn_발표자료.pdf"
    c = canvas.Canvas(str(path), pagesize=(width, height))
    qr_path = build_qr()
    screenshots = {
        2: SHOT_DIR / "replay-card-mobile.png",
        3: SHOT_DIR / "scenario-login-mobile.png",
        4: SHOT_DIR / "cards-mobile.png",
        8: SHOT_DIR / "map-mobile.png",
        9: SHOT_DIR / "navigator-mobile.png",
        10: SHOT_DIR / "report-mobile.png",
    }
    for idx, (title, subtitle, tags) in enumerate(SLIDES):
        dark = idx in {5, 6, 7, 11}
        bg = CHARCOAL if dark else (KB_YELLOW if idx in {0, 13} else IVORY)
        c.setFillColor(HexColor(f"#{bg}"))
        c.rect(0, 0, width, height, fill=1, stroke=0)
        ink = WHITE if dark else CHARCOAL
        accent = KB_YELLOW if dark else GREEN
        pdf_text(c, "KB Re:Turn · KB AI Challenge 2026", 52, 502, 10, ink, True)
        pdf_text(c, title, 52, 420, 34 if idx not in {0, 13} else 39, ink, True)
        pdf_text(c, subtitle, 56, 270, 14, "C6C0B7" if dark else WARM_GRAY)
        for tag_idx, tag in enumerate(tags):
            c.setFillColor(HexColor(f"#{accent}"))
            c.roundRect(56, 185 - tag_idx * 38, 9, 9, 4, fill=1, stroke=0)
            pdf_text(c, tag, 80, 185 - tag_idx * 38, 13, ink, True)
        if idx == 13:
            c.drawImage(str(qr_path), 690, 175, 180, 180, mask="auto")
            pdf_text(c, LIVE_URL.replace("https://", ""), 670, 145, 14, CHARCOAL, True)
        elif idx == 0:
            for card_idx, card in enumerate(
                [CARD_DIR / "KB-NORI2-KBPAY.png", CARD_DIR / "KB-ALL.png", CARD_DIR / "KB-MY-WESH.png"]
            ):
                if card.exists():
                    c.drawImage(str(card), 650 + card_idx * 42, 260 - card_idx * 65, 230, 145, mask="auto", preserveAspectRatio=True)
        elif idx in screenshots and screenshots[idx].exists():
            crop = crop_to_ratio(screenshots[idx], 0.56)
            c.setFillColor(HexColor("#111111"))
            c.roundRect(724, 44, 204, 452, 18, fill=1, stroke=0)
            c.drawImage(str(crop), 734, 54, 184, 432, mask="auto", preserveAspectRatio=False)
            c.setFillColor(HexColor("#090909"))
            c.roundRect(796, 474, 60, 11, 5, fill=1, stroke=0)
            c.setFillColor(HexColor("#5B5B5B"))
            c.roundRect(801, 59, 50, 4, 2, fill=1, stroke=0)
        c.setFillColor(HexColor(f"#{ink}"))
        c.setFont("KBPDF-Bold", 8)
        c.drawRightString(910, 26, f"{idx + 1:02d}")
        c.showPage()
    c.save()
    artifact_path = ARTIFACTS / "KB_ReTurn_발표자료.pdf"
    shutil.copy2(path, artifact_path)
    return artifact_path


def fit_font(text: str, max_width: int, start: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """카드뉴스 문장이 영역을 넘지 않을 때까지 글꼴 크기를 줄인다."""

    path = FONT_BOLD if bold else FONT_REGULAR
    size = start
    while size > 18:
        font = ImageFont.truetype(str(path), size)
        if font.getlength(text) <= max_width:
            return font
        size -= 2
    return ImageFont.truetype(str(path), size)


def build_cardnews() -> Path:
    """모바일 공유 비율 1080×1350의 개인화 혜택 카드뉴스를 만든다."""

    image = Image.new("RGB", (1080, 1350), f"#{IVORY}")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1080, 530), fill=f"#{KB_YELLOW}")
    draw.rectangle((0, 1180, 1080, 1350), fill=f"#{CHARCOAL}")
    regular = ImageFont.truetype(str(FONT_REGULAR), 34)
    medium = ImageFont.truetype(str(FONT_BOLD), 34)
    title = ImageFont.truetype(str(FONT_BOLD), 76)
    amount = ImageFont.truetype(str(FONT_BOLD), 96)
    small = ImageFont.truetype(str(FONT_BOLD), 24)
    draw.text((70, 58), "KB AI Challenge 2026 · KB Re:Turn", font=small, fill=f"#{CHARCOAL}")
    draw.text((70, 135), "카페 결제 20,000원,\n놓친 혜택은?", font=title, fill=f"#{CHARCOAL}", spacing=6)
    draw.text((70, 350), "+2,000원", font=amount, fill=f"#{CHARCOAL}")
    cardnews_subtitle = "노리2 체크카드(KB Pay) 이용 시"
    draw.text(
        (72, 465),
        cardnews_subtitle,
        font=fit_font(cardnews_subtitle, 540, 34),
        fill=f"#{CHARCOAL}",
    )

    card_path = CARD_DIR / "KB-NORI2-KBPAY.png"
    if card_path.exists():
        card = Image.open(card_path).convert("RGBA")
        card.thumbnail((380, 250))
        image.paste(card, (625, 245), card)

    draw.text((70, 595), "실제 받은 혜택", font=regular, fill=f"#{WARM_GRAY}")
    draw.text((70, 650), "0원", font=amount, fill=f"#{CHARCOAL}")
    draw.text((520, 595), "KB카드 이용 시 혜택", font=regular, fill=f"#{WARM_GRAY}")
    draw.text((520, 650), "2,000원", font=amount, fill=f"#{GREEN}")
    draw.line((70, 790, 1010, 790), fill="#D8D2C8", width=2)
    draw.text((70, 845), "혜택 이용 조건", font=medium, fill=f"#{CHARCOAL}")
    bullets = [
        "스타벅스·커피빈 10% 할인",
        "전월실적과 당월 잔여한도 충족",
        "정책 기준일 2026.07.29 · 공식 출처 추적",
    ]
    for idx, bullet in enumerate(bullets):
        y = 915 + idx * 65
        draw.ellipse((72, y + 8, 92, y + 28), fill=f"#{GREEN}")
        draw.text((115, y), bullet, font=medium, fill=f"#{CHARCOAL}")
    draw.text((70, 1228), "놓친 혜택은 확인하고, 다음 결제는 더 똑똑하게.", font=medium, fill=f"#{WHITE}")
    qr = Image.open(build_qr()).convert("RGB").resize((112, 112))
    image.paste(qr, (890, 1205))
    path = ARTIFACTS / "KB_ReTurn_카드뉴스_1080x1350.png"
    image.save(path, optimize=True)
    return path


def clean_temporary_files() -> None:
    """중앙 크롭 등 재생성 가능한 임시 이미지만 제거한다."""

    for path in ARTIFACTS.glob("_*"):
        path.unlink(missing_ok=True)


def main() -> None:
    """발표자료·PDF·카드뉴스를 순서대로 생성하고 임시 파일을 정리한다."""

    ensure_dirs()
    ppt = build_ppt()
    pdf = build_pdf()
    cardnews = build_cardnews()
    clean_temporary_files()
    print(f"created: {ppt}")
    print(f"created: {pdf}")
    print(f"created: {cardnews}")


if __name__ == "__main__":
    main()
