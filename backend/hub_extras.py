import os
import json
import urllib.request
from pathlib import Path


def _http_get_json(url: str, timeout: float = 5.5):
    req = urllib.request.Request(url, headers={"User-Agent": "SupSpeedyStrap/4.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _http_post_json(url: str, body: dict, timeout: float = 6.0):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"User-Agent": "SupSpeedyStrap/4.0", "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def lookup_place_info(place_id: int) -> dict:
    try:
        pid = int(place_id)
        uid = _http_get_json(f"https://apis.roblox.com/universes/v1/places/{pid}/universe").get("universeId")
        if not uid:
            return {"ok": False, "error": "Плейс не найден."}
        info = (_http_get_json(f"https://games.roblox.com/v1/games?universeIds={uid}").get("data") or [{}])[0]
        icon_url = ""
        try:
            th = _http_get_json(f"https://thumbnails.roblox.com/v1/games/icons?universeIds={uid}&returnPolicy=PlaceHolder&size=150x150&format=Png&isCircular=false")
            icon_url = ((th.get("data") or [{}])[0]).get("imageUrl", "")
        except Exception:
            pass
        return {
            "ok": True, "place_id": pid, "universe_id": uid,
            "name": info.get("name", f"Place {pid}"),
            "playing": info.get("playing", 0),
            "creator": (info.get("creator") or {}).get("name", ""),
            "icon": icon_url,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _fetch_asset_prices(asset_ids: list) -> dict:
    """
    Fetches real Robux prices for Roblox avatar items:
    1. Batch query via official catalog.roblox.com/v1/catalog/items/details
    2. Fallback per-item query via economy.roblox.com/v2/assets/{id}/details if missing
    Returns map: asset_id -> {price: int, label: str, kind: 'robux'|'limited'|'free'|'offsale'|'unknown'}
    """
    prices = {}
    clean_ids = [int(aid) for aid in asset_ids if aid]
    if not clean_ids:
        return prices

    # 1. Batch Catalog API (up to 120 items per call — super fast, avoids rate limits)
    try:
        for i in range(0, len(clean_ids), 60):
            batch = clean_ids[i:i + 60]
            payload = {"items": [{"itemType": "Asset", "id": aid} for aid in batch]}
            res = _http_post_json("https://catalog.roblox.com/v1/catalog/items/details", payload, timeout=6.0)
            for item in (res.get("data") or []):
                aid = int(item.get("id") or 0)
                if not aid:
                    continue
                restrictions = item.get("itemRestrictions") or []
                is_lim = any("Limited" in str(r) or "Collectible" in str(r) for r in restrictions)
                lowest_resale = item.get("lowestResalePrice")
                lowest_price = item.get("lowestPrice")
                raw_price = item.get("price")
                status = str(item.get("priceStatus") or "")

                if is_lim and (lowest_resale or lowest_price):
                    p = int(lowest_resale or lowest_price)
                    prices[aid] = {"price": p, "label": f"{p:,} R$ (Lim)".replace(",", " "), "kind": "limited"}
                elif raw_price is not None and int(raw_price) > 0:
                    p = int(raw_price)
                    prices[aid] = {"price": p, "label": f"{p:,} R$".replace(",", " "), "kind": "robux"}
                elif status.lower() == "free" or (raw_price == 0 and status.lower() != "off sale"):
                    prices[aid] = {"price": 0, "label": "Free", "kind": "free"}
                elif status.lower() == "off sale":
                    prices[aid] = {"price": 0, "label": "Offsale", "kind": "offsale"}
                elif lowest_price is not None and int(lowest_price) > 0:
                    p = int(lowest_price)
                    prices[aid] = {"price": p, "label": f"{p:,} R$".replace(",", " "), "kind": "robux"}
                else:
                    prices[aid] = {"price": 0, "label": "Offsale", "kind": "offsale"}
    except Exception:
        pass

    # 2. Fallback Economy API for any missing items (capped at 15 calls to keep speed snappy)
    missing = [aid for aid in clean_ids if aid not in prices][:15]
    for aid in missing:
        try:
            d = _http_get_json(f"https://economy.roblox.com/v2/assets/{aid}/details", timeout=3.5)
            p = d.get("PriceInRobux")
            is_for_sale = bool(d.get("IsForSale"))
            is_lim = bool(d.get("IsLimited") or d.get("IsLimitedUnique"))
            if p is not None and int(p) > 0:
                pv = int(p)
                prices[aid] = {"price": pv, "label": f"{pv:,} R$".replace(",", " ") + (" (Lim)" if is_lim else ""), "kind": "limited" if is_lim else "robux"}
            elif is_for_sale and (p == 0 or p is None):
                prices[aid] = {"price": 0, "label": "Free", "kind": "free"}
            else:
                prices[aid] = {"price": 0, "label": "Offsale", "kind": "offsale"}
        except Exception:
            prices[aid] = {"price": 0, "label": "—", "kind": "unknown"}

    return prices


def inspect_roblox_user(query: str) -> dict:
    """Skin / Avatar Inspector v4.0: Avatar renders + every worn item WITH its Robux price + total skin value."""
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "Введи ник или UserID игрока."}
    try:
        if q.isdigit():
            uid = int(q)
        else:
            arr = _http_post_json("https://users.roblox.com/v1/usernames/users", {"usernames": [q], "excludeBannedUsers": False}).get("data") or []
            if not arr:
                return {"ok": False, "error": f"Игрок «{q}» не найден."}
            uid = int(arr[0]["id"])

        profile = _http_get_json(f"https://users.roblox.com/v1/users/{uid}")
        avatar = _http_get_json(f"https://avatar.roblox.com/v1/users/{uid}/avatar")

        headshot, fullbody = "", ""
        try:
            headshot = ((_http_get_json(f"https://thumbnails.roblox.com/v1/users/avatar-headshot?userIds={uid}&size=150x150&format=Png&isCircular=true").get("data") or [{}])[0]).get("imageUrl", "")
            fullbody = ((_http_get_json(f"https://thumbnails.roblox.com/v1/users/avatar?userIds={uid}&size=352x352&format=Png&isCircular=false").get("data") or [{}])[0]).get("imageUrl", "")
        except Exception:
            pass

        raw_assets = avatar.get("assets") or []
        asset_ids = [a.get("id") for a in raw_assets if a.get("id")]
        price_map = _fetch_asset_prices(asset_ids)

        assets = []
        total_robux = 0
        free_count = 0
        offsale_count = 0
        limited_count = 0

        for a in raw_assets:
            aid = int(a.get("id") or 0)
            pinfo = price_map.get(aid, {"price": 0, "label": "—", "kind": "unknown"})
            pv = int(pinfo["price"])
            kind = pinfo["kind"]
            if kind in ("robux", "limited"):
                total_robux += pv
                if kind == "limited":
                    limited_count += 1
            elif kind == "free":
                free_count += 1
            elif kind == "offsale":
                offsale_count += 1

            assets.append({
                "id": aid,
                "name": a.get("name", "Item"),
                "type": (a.get("assetType") or {}).get("name", "Accessory"),
                "url": f"https://www.roblox.com/catalog/{aid}",
                "price": pv,
                "price_label": pinfo["label"],
                "price_kind": kind,
            })

        return {
            "ok": True,
            "user_id": uid,
            "username": profile.get("name", ""),
            "display_name": profile.get("displayName", ""),
            "created": (profile.get("created") or "")[:10],
            "description": (profile.get("description") or "")[:180],
            "avatar_type": avatar.get("playerAvatarType", "R15"),
            "headshot": headshot,
            "fullbody": fullbody,
            "assets": assets,
            "total_robux": total_robux,
            "free_count": free_count,
            "offsale_count": offsale_count,
            "limited_count": limited_count,
        }
    except Exception as e:
        return {"ok": False, "error": f"Ошибка инспектора: {e}"}


def check_roblox_update_radar(installed_version: str) -> dict:
    try:
        data = _http_get_json("https://clientsettings.roblox.com/v2/client-version/WindowsPlayer")
        live_ver = data.get("clientVersionUpload", "")
        return {
            "ok": True,
            "installed": installed_version or "Не установлен",
            "live": live_ver,
            "version_num": data.get("version", ""),
            "up_to_date": bool(installed_version and live_ver and installed_version.lower() == live_ver.lower()),
        }
    except Exception as e:
        return {"ok": False, "error": str(e), "installed": installed_version, "live": "?"}


def create_desktop_game_shortcut(name: str, place_id: int) -> dict:
    try:
        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
        safe_name = "".join(c for c in name if c not in r'\/:*?"<>|').strip() or f"Roblox_{place_id}"
        sc_path = desktop / f"{safe_name}.url"
        sc_path.write_text(
            f"[InternetShortcut]\nURL=roblox-player:1+launchmode:play+placelauncherurl:https%3A%2F%2Fassetgame.roblox.com%2Fgame%2FPlaceLauncher.ashx%3Frequest%3DRequestGame%26placeId%3D{int(place_id)}\n",
            encoding="utf-8",
        )
        return {"ok": True, "path": str(sc_path)}
    except Exception as e:
        return {"ok": False, "error": str(e)}
