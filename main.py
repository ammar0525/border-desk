"""Border Desk - a three-day document inspection game.

pygame is used only for the window, the OpenGL context, input events and playing sound
(the sounds themselves are synthesised in engine/audio.py).
All drawing goes through OpenGL (see engine/gfx.py).

    python main.py
"""
import ctypes
import sys

import OpenGL
OpenGL.ERROR_CHECKING = False   # must be set before importing OpenGL.GL

import pygame                   # noqa: E402

from engine.gfx import Renderer        # noqa: E402
from game.core import Game, VW, VH   # noqa: E402


def pick_window_size():
    """Largest window (2x, 1.5x or 1x the 1280x800 canvas) that fits the screen."""
    info = pygame.display.Info()
    sw, sh = info.current_w, info.current_h
    for s in (2.0, 1.5, 1.0):
        if VW * s <= sw * 0.95 and VH * s <= sh * 0.88:
            return int(VW * s), int(VH * s)
    s = min(sw * 0.95 / VW, sh * 0.88 / VH)
    return int(VW * s), int(VH * s)


def letterbox(ww, wh):
    """Largest 16:10 area that fits the window, centred: (x, y, w, h)."""
    s = min(ww / VW, wh / VH)
    vw, vh = int(VW * s), int(VH * s)
    return (ww - vw) // 2, (wh - vh) // 2, vw, vh


def open_window(size):
    """Create the window with an OpenGL 3.3 core-profile context.
    Anti-aliasing is done in an offscreen multisampled framebuffer (engine/gfx.py)."""
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    if sys.platform == 'darwin':
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG, 1)
    try:
        return pygame.display.set_mode(size, pygame.DOUBLEBUF | pygame.OPENGL | pygame.RESIZABLE)
    except pygame.error as exc:
        raise SystemExit(f'Could not create an OpenGL 3.3 context: {exc}\n'
                         'Update your graphics driver.')


def main():
    if sys.platform == 'win32':
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    pygame.mixer.pre_init(44100, -16, 2, 512)    # small buffer: stamps and clicks land on time
    pygame.init()
    ww, wh = pick_window_size()
    pygame.display.set_caption('Border Desk')
    open_window((ww, wh))

    view = [letterbox(ww, wh)]                  # the game's area of the window (changes on resize)
    renderer = Renderer(ww, wh, view[0])
    game = Game(renderer)

    def v(pos):
        ox, oy, vw, vh = view[0]
        return (pos[0] - ox) * VW / vw, (pos[1] - oy) * VH / vh

    def resized(w, h):
        if w < 64 or h < 64:                     # minimised
            return
        view[0] = letterbox(w, h)
        renderer.resize(w, h, view[0])

    clock = pygame.time.Clock()
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.WINDOWSIZECHANGED:   # resized, maximised or restored
                resized(ev.x, ev.y)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F11:             # fullscreen on and off
                    pygame.display.toggle_fullscreen()
                    resized(*pygame.display.get_window_size())
                elif game.on_key(ev.key) == 'quit':
                    running = False
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                game.mouse_down(*v(ev.pos))
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                game.mouse_up(*v(ev.pos))
            elif ev.type == pygame.MOUSEMOTION:
                game.mouse_move(*v(ev.pos))
            elif ev.type == pygame.MOUSEWHEEL:
                game.on_wheel(ev.y)
        game.update(dt)
        renderer.begin_frame()
        game.draw()
        renderer.flush()
        renderer.present(game.t, game.flash, game.fx)
        pygame.display.flip()
    pygame.quit()


if __name__ == '__main__':
    main()
