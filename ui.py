"""HTML building blocks for the Streamlit UI. Pure functions: they return strings and never touch Streamlit.

Colours are tints and `inherit` wherever possible so the same markup reads in the light and dark themes.
Every piece of text passes through `esc`, which escapes HTML and then turns **bold** into <b>.
"""

import html
import re

ACCENTS = {"good": "#1E8E3E", "fair": "#2B7BD6", "poor": "#E37400", "bad": "#D93025"}
UNITED_BLUE = "#005DAA"
BAR_MIN_PCT = 2  # a non-zero bar never shrinks below this, so it stays visible

CSS = """
<style>
.ud-hero{margin:.25rem 0 1.25rem}
.ud-eyebrow{font-size:.74rem;letter-spacing:.09em;text-transform:uppercase;font-weight:700;color:#2B7BD6}
.ud-title{font-size:2.3rem;font-weight:700;line-height:1.1;margin:.2rem 0 .35rem;letter-spacing:-.01em}
.ud-lede{opacity:.75;margin:0}
.ud-chips{display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.85rem}
.ud-chip{font-size:.8rem;padding:.22rem .7rem;border-radius:999px;border:1px solid rgba(128,128,128,.3);
  background:rgba(43,123,214,.08);white-space:nowrap}
.ud-chip b{font-weight:700}
.ud-card{border:1px solid rgba(128,128,128,.25);border-radius:14px;padding:1.1rem 1.25rem;margin:.25rem 0 1rem}
.ud-verdict{border-left:6px solid var(--ud-accent);background:color-mix(in srgb,var(--ud-accent) 9%,transparent)}
.ud-kicker{font-size:.74rem;text-transform:uppercase;letter-spacing:.09em;font-weight:800;color:var(--ud-accent)}
.ud-headline{font-size:1.45rem;font-weight:700;line-height:1.25;margin:.2rem 0 .25rem}
.ud-sub{opacity:.85;margin:0}
.ud-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:.9rem;margin-top:1rem}
.ud-stat-label{font-size:.76rem;opacity:.7}
.ud-stat-value{font-size:1.35rem;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.3}
.ud-stat-note{font-size:.76rem;opacity:.7}
.ud-bars{margin-top:1rem;display:grid;grid-template-columns:auto 1fr auto;gap:.45rem .75rem;align-items:center;
  font-size:.85rem}
.ud-bars .v{font-variant-numeric:tabular-nums;font-weight:600;text-align:right}
.ud-track{height:10px;border-radius:99px;background:rgba(128,128,128,.18);overflow:hidden}
.ud-fill{height:100%;border-radius:99px}
.ud-why{margin:1rem 0 0;padding-left:1.1rem;font-size:.92rem}
.ud-why li{margin:.2rem 0}
.ud-options{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.75rem;margin:.25rem 0 1rem}
.ud-option{border:1px solid rgba(128,128,128,.25);border-radius:14px;padding:1rem 1.1rem}
.ud-option.best{border:2px solid #2B7BD6;background:rgba(43,123,214,.08)}
.ud-option-name{font-weight:700;display:flex;justify-content:space-between;align-items:center;gap:.5rem}
.ud-badge{font-size:.66rem;font-weight:800;text-transform:uppercase;letter-spacing:.06em;background:#2B7BD6;
  color:#fff;border-radius:999px;padding:.12rem .55rem}
.ud-net{font-size:1.5rem;font-weight:700;font-variant-numeric:tabular-nums;margin-top:.35rem}
.ud-net-label{font-size:.76rem;opacity:.7}
.ud-option .ud-track{margin:.6rem 0 .2rem;height:6px}
.ud-option dl{display:grid;grid-template-columns:1fr auto;gap:.2rem .75rem;margin:.6rem 0 0;padding:0;font-size:.85rem}
.ud-option dt{opacity:.7}
.ud-option dd{margin:0;text-align:right;font-variant-numeric:tabular-nums}
.ud-big{font-size:2.6rem;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.1;margin:.2rem 0 .4rem}
.ud-empty{border:1px dashed rgba(128,128,128,.45);border-radius:14px;padding:.9rem 1.1rem;opacity:.85;
  font-size:.92rem;margin:.25rem 0 .5rem}
.ud-foot{font-size:.78rem;opacity:.6;margin-top:1.5rem}
</style>
"""

_BOLD = re.compile(r"\*\*(.+?)\*\*")


def esc(text: str) -> str:
    """Escape HTML, then render **bold** markers."""
    return _BOLD.sub(r"<b>\1</b>", html.escape(str(text)))


def money(x: float) -> str:
    return f"-${-x:,.2f}" if x < 0 else f"${x:,.2f}"


def bar_pct(value: float, largest: float) -> float:
    """Width of a bar as a percentage of the largest one, clamped to 0–100."""
    if largest <= 0 or value <= 0:
        return 0.0
    return max(BAR_MIN_PCT, min(100.0, value / largest * 100))


def _bar(pct: float, color: str) -> str:
    return f'<div class="ud-track"><div class="ud-fill" style="width:{pct:.1f}%;background:{color}"></div></div>'


def hero(title: str, lede: str, chips: list[str]) -> str:
    chip_html = "".join(f'<span class="ud-chip">{esc(c)}</span>' for c in chips)
    return (f'<div class="ud-hero"><div class="ud-eyebrow">MileagePlus · 2026 rules</div>'
            f'<div class="ud-title">{esc(title)}</div><p class="ud-lede">{esc(lede)}</p>'
            f'<div class="ud-chips">{chip_html}</div></div>')


def pay_vs_get(pay: float, get: float, accent: str) -> str:
    """Two bars: what you pay against what you get back."""
    largest = max(pay, get)
    return ('<div class="ud-bars">'
            f'<span>You pay</span>{_bar(bar_pct(pay, largest), "rgba(128,128,128,.55)")}'
            f'<span class="v">{money(pay)}</span>'
            f'<span>You get</span>{_bar(bar_pct(get, largest), accent)}<span class="v">{money(get)}</span>'
            '</div>')


def verdict_card(level: str, headline: str, sub: str = "", stats: list[tuple[str, str, str]] | None = None,
                 bars: str = "", reasons: list[str] | None = None, kicker: str = "Verdict") -> str:
    accent = ACCENTS.get(level, ACCENTS["fair"])
    parts = [f'<div class="ud-card ud-verdict" style="--ud-accent:{accent}">',
             f'<div class="ud-kicker">{esc(kicker)}</div>',
             f'<div class="ud-headline">{esc(headline)}</div>']
    if sub:
        parts.append(f'<p class="ud-sub">{esc(sub)}</p>')
    if stats:
        cells = "".join(
            f'<div><div class="ud-stat-label">{esc(label)}</div><div class="ud-stat-value">{esc(value)}</div>'
            + (f'<div class="ud-stat-note">{esc(note)}</div>' if note else "") + "</div>"
            for label, value, note in stats)
        parts.append(f'<div class="ud-stats">{cells}</div>')
    parts.append(bars)
    if reasons:
        parts.append('<ul class="ud-why">' + "".join(f"<li>{esc(r)}</li>" for r in reasons) + "</ul>")
    parts.append("</div>")
    return "".join(parts)


def option_cards(rows: list[dict], best_name: str, extra: dict[str, list[tuple[str, str]]] | None = None) -> str:
    """One card per way of paying, the cheapest net cost marked. Each row: name, net, details [(label, value)]."""
    largest = max((r["net"] for r in rows), default=0)
    cards = []
    for r in rows:
        is_best = r["name"] == best_name
        badge = '<span class="ud-badge">Best</span>' if is_best else ""
        color = "#2B7BD6" if is_best else "rgba(128,128,128,.55)"
        details = r["details"] + (extra or {}).get(r["name"], [])
        dl = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in details)
        cards.append(
            f'<div class="ud-option{" best" if is_best else ""}">'
            f'<div class="ud-option-name"><span>{esc(r["name"])}</span>{badge}</div>'
            f'<div class="ud-net">{money(r["net"])}</div><div class="ud-net-label">net cost</div>'
            f'{_bar(bar_pct(r["net"], largest), color)}<dl>{dl}</dl></div>')
    return f'<div class="ud-options">{"".join(cards)}</div>'


def big_number(label: str, value: str, sentence: str) -> str:
    return (f'<div class="ud-card"><div class="ud-stat-label">{esc(label)}</div>'
            f'<div class="ud-big">{esc(value)}</div><p class="ud-sub">{esc(sentence)}</p></div>')


def empty_state(text: str) -> str:
    return f'<div class="ud-empty">{esc(text)}</div>'


def footnote(text: str) -> str:
    return f'<div class="ud-foot">{esc(text)}</div>'
