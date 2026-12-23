"""The games' pictures in the menu: /config/covers/<slug>.png or .jpg. They are the games' own artwork,
so they stay with the player's data and are not part of the image."""
import os
from PIL import ImageGrab

COVERS = '/config/covers'


def picture_file(slug):
    for ext in ('.png', '.jpg'):
        if os.path.exists(os.path.join(COVERS, slug + ext)):
            return os.path.join(COVERS, slug + ext)
    return None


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
