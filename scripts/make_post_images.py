"""Compose the Burp screenshots in imgs/ into two images for the LinkedIn post.

Run: uv run --with pillow python scripts/make_post_images.py

Pillow is not a project dependency: it is only needed for this one-off step, and only
reads our own PNG screenshots (no ImageMath, no untrusted input).
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMGS = ROOT / "imgs"
FONTS = Path("C:/Windows/Fonts")

WIDTH = 1700
PAD = 28
BG = (246, 247, 249)
INK = (30, 34, 40)
MUTED = (95, 102, 112)
RED = (200, 40, 40)
GREEN = (24, 128, 72)
BLUE = (36, 99, 200)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


TITLE = font("segoeuib.ttf", 46)
SUB = font("segoeui.ttf", 26)
BADGE = font("segoeuib.ttf", 26)
LABEL = font("consolab.ttf", 24)
FOOT = font("segoeui.ttf", 21)


def compose(
    out: str, title: str, title_color: tuple, subtitle: str, panels: list, footer: str
) -> None:
    shots = []
    for file, badge, color, label in panels:
        img = Image.open(IMGS / file).convert("RGB")
        scale = (WIDTH - 2 * PAD) / img.width
        shots.append(
            (img.resize((WIDTH - 2 * PAD, round(img.height * scale))), badge, color, label)
        )

    header_h, label_h, gap, footer_h = 150, 62, 26, 70
    height = header_h + sum(label_h + s[0].height + gap for s in shots) + footer_h
    canvas = Image.new("RGB", (WIDTH, height), BG)
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, WIDTH, 12], fill=title_color)
    draw.text((PAD, 34), title, font=TITLE, fill=title_color)
    draw.text((PAD, 98), subtitle, font=SUB, fill=MUTED)

    y = header_h
    for img, badge, color, label in shots:
        bx = draw.textbbox((0, 0), badge, font=BADGE)
        bw = bx[2] - bx[0] + 32
        draw.rounded_rectangle([PAD, y + 8, PAD + bw, y + 50], radius=10, fill=color)
        draw.text((PAD + 16, y + 12), badge, font=BADGE, fill="white")
        draw.text((PAD + bw + 18, y + 16), label, font=LABEL, fill=INK)
        y += label_h
        draw.rectangle(
            [PAD - 3, y - 3, PAD + img.width + 2, y + img.height + 2], outline=color, width=3
        )
        canvas.paste(img, (PAD, y))
        y += img.height + gap

    draw.text((PAD, y + 10), footer, font=FOOT, fill=MUTED)
    canvas.save(IMGS / out, optimize=True)
    print(f"wrote imgs/{out} ({canvas.width}x{canvas.height})")


def main() -> None:
    compose(
        "post_beforefix.png",
        "BEFORE: REST is protected. MCP is wide open.",
        RED,
        "FastAPI app-wide JWT dependency + app.mcp() without auth. Same data, no token, "
        "only the entrance differs.",
        [
            (
                "beforefix_rest_notoken_blocked.png",
                "401 BLOCKED",
                GREEN,
                "REST  GET /customers/bob/orders/2002   (no Authorization header)",
            ),
            (
                "beforefix_mcp_notoken_succeeded.png",
                "200 LEAKED",
                RED,
                "MCP   tools/call get_customer_order(bob, 2002)   (no Authorization header)",
            ),
        ],
        "FastAPI dependencies, including global ones, do not run for MCP tools.  "
        "Burp Suite Repeater, local demo service.",
    )
    compose(
        "post_afterfix.png",
        "AFTER: app.mcp(auth=JWTVerifier(...)) + identity from the token",
        GREEN,
        "Every attack fails. Only the legitimate request gets data.",
        [
            (
                "afterfix_mcp_notoken_401.png",
                "401 BLOCKED",
                GREEN,
                "Same MCP attack as BEFORE   (no Authorization header)",
            ),
            (
                "afterfix_a3.png",
                "DENIED",
                GREEN,
                "alice's valid token asks for bob's order 2002  ->  \"order 2002 not found\"",
            ),
            ("afterfix_a4.png", "401 BLOCKED", GREEN, "Forged alg=none token claiming to be bob"),
            (
                "afterfix_valid_access.png",
                "200 ALLOWED",
                BLUE,
                "alice's valid token  ->  only alice's own orders",
            ),
        ],
        'User identity comes from TokenClaim("sub"), never from tool arguments.  '
        "Burp Suite Repeater, local demo service.",
    )


if __name__ == "__main__":
    main()
