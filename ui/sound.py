"""Звуковые эффекты: выстрел, попадание, потопление, разрушение форта — по три варианта каждого."""
import os

import pygame

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sounds")
KINDS = ("cannon", "hit", "sink", "fort")
VARIANTS = (1, 2, 3)


class SoundBank:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        self.settings = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            pygame.mixer.set_num_channels(16)
            for k in KINDS:
                for v in VARIANTS:
                    p = os.path.join(DIR, f"{k}_{v}.wav")
                    if os.path.exists(p):
                        self.sounds[(k, v)] = pygame.mixer.Sound(p)
            self.ok = bool(self.sounds)
        except (pygame.error, OSError):
            self.ok = False

    def bind(self, settings):
        """settings — словарь настроек приложения (там же хранится выбор вариантов и громкость)."""
        self.settings = settings
        settings.setdefault("sound_on", True)
        settings.setdefault("volume", 80)
        settings.setdefault("sound_variant", {k: 1 for k in KINDS})

    def variant(self, kind):
        return int(self.settings.get("sound_variant", {}).get(kind, 1))

    def play(self, kind, variant=None, volume=1.0, force=False):
        """Проиграть эффект kind выбранным (или указанным) вариантом."""
        if not self.ok or (not self.settings.get("sound_on", True) and not force):
            return
        s = self.sounds.get((kind, variant or self.variant(kind)))
        if s is None:
            return
        vol = self.settings.get("volume", 80) / 100 * volume
        ch = s.play()
        if ch is not None:
            ch.set_volume(max(0.0, min(1.0, vol)))

    def stop(self):
        if self.ok:
            pygame.mixer.stop()


BANK = None


def bank():
    global BANK
    if BANK is None:
        BANK = SoundBank()
    return BANK


def play(kind, **kw):
    bank().play(kind, **kw)
