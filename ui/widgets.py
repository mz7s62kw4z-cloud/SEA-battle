"""Простые виджеты интерфейса в «книжном» стиле."""
import os

import pygame

from . import art

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
_fonts = {}


def font(size, kind="serif", bold=False):
    key = (size, kind, bold)
    if key not in _fonts:
        if kind == "hand":
            path = os.path.join(ASSETS, "Caveat.ttf")
        else:
            path = os.path.join(ASSETS, "PTSerif-Bold.ttf" if bold else "PTSerif-Regular.ttf")
        try:
            _fonts[key] = pygame.font.Font(path, size)
        except (FileNotFoundError, OSError):
            _fonts[key] = pygame.font.Font(None, int(size * 1.3))
    return _fonts[key]


INK = art.INK
BTN = (214, 196, 150)
BTN_HOT = (230, 206, 130)
BTN_ON = (160, 196, 214)
BTN_OFF = (205, 200, 190)


def text(surf, s, pos, size=18, color=INK, kind="serif", bold=False, center=False, right=False):
    img = font(size, kind, bold).render(str(s), True, color)
    r = img.get_rect()
    if center:
        r.center = pos
    elif right:
        r.topright = pos
    else:
        r.topleft = pos
    surf.blit(img, r)
    return r


def wrap(s, size, width, kind="serif", bold=False):
    f = font(size, kind, bold)
    lines = []
    for para in str(s).split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            t = (cur + " " + w).strip()
            if f.size(t)[0] <= width or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


class Button:
    _wash_cache = {}

    def __init__(self, rect, label, cb=None, size=18, toggle=False, on=False, enabled=True, key=None, kind="serif"):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.cb = cb
        self.size = size
        self.toggle = toggle
        self.on = on
        self.enabled = enabled
        self.hot = False
        self.key = key
        self.kind = kind
        self.visible = True

    def _bg(self, col):
        k = (self.rect.size, col)
        if k not in Button._wash_cache:
            Button._wash_cache[k] = art.wash(self.rect.w, self.rect.h, col, seed=hash(k) & 0xffff)
        return Button._wash_cache[k]

    def draw(self, surf):
        if not self.visible:
            return
        col = BTN_OFF if not self.enabled else (BTN_ON if self.on else (BTN_HOT if self.hot else BTN))
        surf.blit(self._bg(col), self.rect)
        lab = self.label() if callable(self.label) else self.label
        c = (140, 130, 120) if not self.enabled else INK
        f = font(self.size, self.kind)
        img = f.render(lab, True, c)
        if img.get_width() > self.rect.w - 8:
            img = pygame.transform.smoothscale(img, (self.rect.w - 8, int(img.get_height() * (self.rect.w - 8) / img.get_width())))
        surf.blit(img, img.get_rect(center=self.rect.center))

    def event(self, e):
        if not self.visible:
            return False
        if e.type == pygame.MOUSEMOTION:
            self.hot = self.rect.collidepoint(e.pos)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.collidepoint(e.pos) and self.enabled:
            if self.toggle:
                self.on = not self.on
            if self.cb:
                self.cb()
            return True
        return False


class TextInput:
    def __init__(self, rect, value="", size=18, maxlen=60, placeholder=""):
        self.rect = pygame.Rect(rect)
        self.value = value
        self.size = size
        self.maxlen = maxlen
        self.focus = False
        self.placeholder = placeholder
        self.on_enter = None

    def draw(self, surf):
        pygame.draw.rect(surf, (252, 249, 240), self.rect, border_radius=4)
        pygame.draw.rect(surf, INK if self.focus else (150, 140, 120), self.rect, 2 if self.focus else 1, border_radius=4)
        v = self.value or (self.placeholder if not self.focus else "")
        col = INK if self.value else (150, 140, 120)
        img = font(self.size).render(v + ("|" if self.focus and (pygame.time.get_ticks() // 500) % 2 else ""), True, col)
        clip = surf.get_clip()
        surf.set_clip(self.rect.inflate(-6, 0))
        surf.blit(img, (self.rect.x + 6, self.rect.centery - img.get_height() // 2))
        surf.set_clip(clip)

    def set_focus(self, f):
        if f != self.focus:
            self.focus = f
            try:   # экранная клавиатура на телефоне
                if f:
                    pygame.key.start_text_input()
                    pygame.key.set_text_input_rect(self.rect)
                else:
                    pygame.key.stop_text_input()
            except Exception:
                pass

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.set_focus(self.rect.collidepoint(e.pos))
            return self.focus
        if self.focus and e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                self.value = self.value[:-1]
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.on_enter:
                    self.on_enter()
                else:
                    self.set_focus(False)
            elif e.key == pygame.K_ESCAPE:
                self.set_focus(False)
            elif e.key == pygame.K_v and (e.mod & pygame.KMOD_CTRL):
                try:
                    pygame.scrap.init()
                    t = pygame.scrap.get(pygame.SCRAP_TEXT)
                    if t:
                        self.value = (self.value + t.decode("utf-8", "ignore").strip("\x00"))[:self.maxlen]
                except Exception:
                    pass
            return True
        if self.focus and e.type == pygame.TEXTINPUT:
            self.value = (self.value + e.text)[:self.maxlen]
            return True
        return False


class Slider:
    def __init__(self, rect, lo, hi, value, step=1):
        self.rect = pygame.Rect(rect)
        self.lo, self.hi, self.value, self.step = lo, hi, value, step
        self.drag = False

    def draw(self, surf):
        y = self.rect.centery
        pygame.draw.line(surf, (150, 140, 120), (self.rect.x, y), (self.rect.right, y), 3)
        t = (self.value - self.lo) / (self.hi - self.lo)
        x = self.rect.x + t * self.rect.w
        pygame.draw.circle(surf, art.SIDE_COL[0], (x, y), 10)
        pygame.draw.circle(surf, INK, (x, y), 10, 2)

    def _set(self, px):
        t = min(1, max(0, (px - self.rect.x) / self.rect.w))
        v = self.lo + t * (self.hi - self.lo)
        self.value = int(round(v / self.step) * self.step)

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.inflate(0, 20).collidepoint(e.pos):
            self.drag = True
            self._set(e.pos[0])
            return True
        if e.type == pygame.MOUSEBUTTONUP:
            self.drag = False
        if e.type == pygame.MOUSEMOTION and self.drag:
            self._set(e.pos[0])
            return True
        return False


class ListBox:
    def __init__(self, rect, size=17):
        self.rect = pygame.Rect(rect)
        self.items = []   # (label, value)
        self.sel = None
        self.size = size
        self.scroll = 0
        self.on_double = None
        self._last_click = 0
        self._drag = None

    @property
    def row_h(self):
        return self.size + 12

    def draw(self, surf):
        pygame.draw.rect(surf, (250, 246, 236), self.rect, border_radius=4)
        pygame.draw.rect(surf, (150, 140, 120), self.rect, 1, border_radius=4)
        clip = surf.get_clip()
        surf.set_clip(self.rect.inflate(-2, -2))
        for i, (lab, _) in enumerate(self.items):
            r = pygame.Rect(self.rect.x + 2, self.rect.y + 2 + i * self.row_h - self.scroll, self.rect.w - 4, self.row_h)
            if i == self.sel:
                pygame.draw.rect(surf, (200, 222, 232), r)
            text(surf, lab, (r.x + 8, r.y + 5), self.size)
        surf.set_clip(clip)

    def value(self):
        if self.sel is not None and 0 <= self.sel < len(self.items):
            return self.items[self.sel][1]
        return None

    def _max_scroll(self):
        return max(0, len(self.items) * self.row_h - self.rect.h + 4)

    def event(self, e):
        if e.type == pygame.MOUSEMOTION and self._drag is not None:
            y0, s0 = self._drag
            if abs(e.pos[1] - y0) > 8:
                self.scroll = min(self._max_scroll(), max(0, s0 - (e.pos[1] - y0)))
            return True
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self._drag is not None:
            self._drag = None
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and self.rect.collidepoint(e.pos):
            if e.button == 1:
                self._drag = (e.pos[1], self.scroll)
                i = (e.pos[1] - self.rect.y - 2 + self.scroll) // self.row_h
                if 0 <= i < len(self.items):
                    now = pygame.time.get_ticks()
                    if self.sel == i and now - self._last_click < 400 and self.on_double:
                        self.on_double()
                    self.sel = i
                    self._last_click = now
                return True
            if e.button in (4, 5):
                self.scroll = max(0, self.scroll + (-30 if e.button == 4 else 30))
                return True
        if e.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            self.scroll = min(self._max_scroll(), max(0, self.scroll - e.y * 30))
            return True
        return False


class Toast:
    def __init__(self):
        self.msgs = []

    def add(self, s, secs=3.0, color=INK):
        self.msgs.append([s, secs, color])
        self.msgs = self.msgs[-4:]

    def update(self, dt):
        for m in self.msgs:
            m[1] -= dt
        self.msgs = [m for m in self.msgs if m[1] > 0]

    def draw(self, surf, cx, y):
        for i, (s, t, col) in enumerate(self.msgs):
            img = font(20, "serif").render(s, True, col)
            r = img.get_rect(midtop=(cx, y + i * 38))
            bg = r.inflate(28, 12)
            sh = pygame.Surface(bg.size, pygame.SRCALPHA)
            sh.fill((250, 245, 230, int(230 * min(1, t * 2))))
            surf.blit(sh, bg)
            pygame.draw.rect(surf, INK, bg, 1, border_radius=6)
            surf.blit(img, r)
