"""RISK agent. It can only say NO. It never looks for reasons to buy, only for reasons not to.
It also sizes each trade."""
import datetime as dt

from crypto import config


def equity(state):
    return state["cash"] + sum(p.get("last_value", p["cost_usd"]) for p in state["positions"].values())


def can_buy_anything(state, now):
    """(ok, reason) for the whole wallet, before looking at any coin."""
    if config.MODE != "paper":
        return False, f"mode '{config.MODE}' is not supported (paper only)"
    if state.get("paused"):
        return False, "paused (crypto/PAUSE): no new memecoin buys"
    if state.get("halted"):
        return False, f"kill switch on: {state['halted']}"
    until = state.get("streak_pause_until")
    if until and dt.datetime.fromisoformat(until) > now:
        n = state.get("stats", {}).get("loss_streak", 0)
        return False, f"{n} losses in a row: cooling off until {until[11:16]} UTC"
    eq = equity(state)
    if eq < config.KILL_SWITCH_EQUITY_USD:
        state["halted"] = f"wallet fell to ${eq:.2f} on {now.date()} (limit ${config.KILL_SWITCH_EQUITY_USD:.2f})"
        return False, "kill switch triggered: " + state["halted"]
    day = state["daily"]
    open_loss = sum(min(0.0, p.get("last_value", p["cost_usd"]) - p["cost_usd"]) for p in state["positions"].values())
    if -(day["realized"] + open_loss) >= config.DAILY_LOSS_LIMIT_USD:
        return False, f"daily loss limit hit (${-(day['realized'] + open_loss):.2f} today)"
    if len(state["positions"]) >= config.MAX_OPEN_POSITIONS:
        return False, f"already holding {len(state['positions'])} coins (max {config.MAX_OPEN_POSITIONS})"
    if state["cash"] < 0.5 + config.FEE_USD_PER_SWAP:
        return False, "not enough cash"
    return True, ""


def approve(state, mint, now):
    """(ok, reason, size_usd) for one coin."""
    if mint in state["positions"]:
        return False, "already holding it", 0
    until = state["cooldown"].get(mint)
    if until and dt.datetime.fromisoformat(until) > now:
        return False, "sold recently (cooldown)", 0
    size = min(config.MAX_TRADE_USD, state["cash"] - config.FEE_USD_PER_SWAP)
    if size < 0.5:
        return False, "not enough cash", 0
    return True, "", round(size, 2)
