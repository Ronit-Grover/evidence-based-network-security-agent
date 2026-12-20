"""Presentation-only adapter: frozen CLI, tools, decisions and validation."""
from round_c import cli
from .renderer import render

if __name__ == '__main__':
    cli.render = render
    cli.main()
