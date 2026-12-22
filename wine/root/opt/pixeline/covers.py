"""Draws the game picker: the background with its heading, and one CD cover per game. Pictures come
from /config/covers/<slug>.png or .jpg. They are the games' own artwork, so they stay with the
player's data and are not part of the image."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageOps

COVERS = '/config/covers'
CARD, PICTURE = (180, 160), (180, 118)
GROUND, PAPER, INK, YELLOW = '#12383d', '#fff6e3', '#1b2b2e', '#ffd23f'
FONT = '/usr/share/fonts/truetype/comfortaa/Comfortaa-Bold.ttf'
BODY = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
AA = 4  # shapes are drawn this much larger, then scaled down for smooth edges


def rounded(size, radius):
    mask = Image.new('L', (size[0] * AA, size[1] * AA), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] * AA - 1, size[1] * AA - 1), radius * AA, fill=255)
    return mask.resize(size, Image.LANCZOS)


def disc(d, label=YELLOW):
    """A CD with a faint rainbow sheen."""
    n = d * AA
    hue = Image.new('L', (n, n))
    hue.paste(ImageOps.invert(Image.linear_gradient('L').resize((n, n))))
    sheen = Image.merge('HSV', (hue, Image.new('L', (n, n), 60), Image.new('L', (n, n), 235))).convert('RGB')
    mask = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, n - 1, n - 1), fill=255)
    pen = ImageDraw.Draw(sheen)
    pen.ellipse((n * .3, n * .3, n * .7, n * .7), fill=label)
    draw.ellipse((n * .43, n * .43, n * .57, n * .57), fill=0)
    out = sheen.convert('RGBA')
    out.putalpha(mask)
    return out.resize((d, d), Image.LANCZOS)


def background(size, title):
    img = Image.new('RGB', size, GROUND)
    font = ImageFont.truetype(FONT, 38)
    d = 44
    width = d + 14 + font.getlength(title)
    x = int((size[0] - width) / 2)
    cd = disc(d)
    img.paste(cd, (x, 15), cd)
    ImageDraw.Draw(img).text((x + d + 14, 37), title, font=font, fill=YELLOW, anchor='lm')
    return img


def wrap(text, font, width):
    lines = ['']
    for word in text.split():
        trial = (lines[-1] + ' ' + word).strip()
        if lines[-1] and font.getlength(trial) > width:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def picture_file(slug):
    for ext in ('.png', '.jpg'):
        if os.path.exists(os.path.join(COVERS, slug + ext)):
            return os.path.join(COVERS, slug + ext)
    return None


def pill(text):
    """The button that leads back to the front page."""
    font = ImageFont.truetype(BODY, 17)
    size = (int(font.getlength(text)) + 58, 44)
    img = Image.new('RGB', size, YELLOW)
    draw = ImageDraw.Draw(img)
    draw.polygon([(18, 22), (30, 14), (30, 30)], fill=INK)
    draw.text((40, 22), text, font=font, fill=INK, anchor='lm')
    out = Image.new('RGB', size, GROUND)
    out.paste(img, (0, 0), rounded(size, 22))
    return out


def card(slug, title, busy=False, count=0):
    """One cover: the picture with the title below. `busy` is how it looks once tapped. With `count`
    it stands for a series of that many games."""
    img = Image.new('RGB', CARD, YELLOW if busy else PAPER)
    try:
        with Image.open(picture_file(slug)) as f:
            pic = ImageOps.fit(f.convert('RGB'), PICTURE, Image.LANCZOS)
    except (OSError, AttributeError):  # none yet, or unreadable: show a disc instead
        pic = Image.new('RGB', PICTURE, '#c8102e')
        cd = disc(84)
        pic.paste(cd, ((PICTURE[0] - 84) // 2, (PICTURE[1] - 84) // 2), cd)
    img.paste(pic, (0, 0))
    if count:
        badge = Image.new('RGB', (34, 26), YELLOW)
        ImageDraw.Draw(badge).text((17, 13), str(count), font=ImageFont.truetype(BODY, 15), fill=INK, anchor='mm')
        img.paste(badge, (CARD[0] - 42, 8), rounded((34, 26), 13))
    font, text = ImageFont.truetype(BODY, 14), 'Starter …' if busy else title
    lines = wrap(text, font, CARD[0] - 14)
    if len(lines) > 2:
        font = ImageFont.truetype(BODY, 12)
        lines = wrap(text, font, CARD[0] - 14)
    for width in range(CARD[0] - 14, 40, -4):  # narrow it while it still fits, for even lines
        if len(wrap(text, font, width)) > len(lines):
            break
        lines = wrap(text, font, width)
    middle = (PICTURE[1] + CARD[1]) / 2
    for i, line in enumerate(lines):
        ImageDraw.Draw(img).text((CARD[0] / 2, middle + (i - (len(lines) - 1) / 2) * 16), line,
                                 font=font, fill=INK, anchor='mm')
    out = Image.new('RGB', CARD, GROUND)
    out.paste(img, (0, 0), rounded(CARD, 10))
    return out


def snapshot(slug, best):
    """Save a picture of the running game if it is richer than the best so far; returns the best.
    Taken from the outer 24-bit screen, as Pillow cannot read the games' 16-bit one. Only for games
    without a cover, so new discs get a picture the first time they are played."""
    try:
        img = ImageGrab.grab(xdisplay=os.environ['DISPLAY']).convert('RGB')
        box = img.getbbox()
        if not box:
            return best
        img = img.crop(box)
        score = img.entropy()
        if score > best:
            os.makedirs(COVERS, exist_ok=True)
            tmp = os.path.join(COVERS, '.new.png')
            img.save(tmp)
            os.replace(tmp, os.path.join(COVERS, slug + '.png'))
        return max(best, score)
    except (OSError, ValueError):
        return best
