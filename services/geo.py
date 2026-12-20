"""IP 归属地查询。

思路：先判断是不是内网/本机地址（直接标“本机”），再用公开的免费
IP 归属地接口查询省份，结果按 IP 缓存在内存里，避免重复请求。
网络不可用时优雅降级为“未知”，绝不让留言接口因此报错。
"""

from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request

# 两个免费接口互为备份：ipwho.is（https）优先，ip-api.com（http）兜底
_IPWHO_URL = "https://ipwho.is/{ip}?lang=zh-CN"
_IPAPI_URL = "http://ip-api.com/json/{ip}?lang=zh-CN&fields=status,country,regionName,city"

TIMEOUT = 2.0          # 秒，超时就放弃，不阻塞留言
CACHE: dict[str, tuple[str, str]] = {}


def is_private(ip: str) -> bool:
    """内网、回环、保留地址返回 True。"""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True
    return (
        addr.is_private
        or addr.is_loopback
        or addr.is_reserved
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
    )


def _fetch_json(url: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "TreeHole-Flask/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8", "ignore"))


def _query_ipwho(ip: str) -> tuple[str, str] | None:
    try:
        data = _fetch_json(_IPWHO_URL.format(ip=urllib.parse.quote(ip)))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    if not data.get("success"):
        return None
    country = (data.get("country") or "").strip()
    region = (data.get("region") or "").strip()
    city = (data.get("city") or "").strip()
    return country, region or city


def _query_ipapi(ip: str) -> tuple[str, str] | None:
    try:
        data = _fetch_json(_IPAPI_URL.format(ip=urllib.parse.quote(ip)))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    if data.get("status") != "success":
        return None
    country = (data.get("country") or "").strip()
    region = (data.get("regionName") or "").strip()
    city = (data.get("city") or "").strip()
    return country, region or city


def lookup(ip: str) -> tuple[str, str]:
    """返回 (国家, 省份)。

    内网地址 → ("", "本机")
    查询失败 → ("", "未知")
    """
    ip = (ip or "").strip()
    if not ip:
        return "", "未知"
    if is_private(ip):
        return "", "本机"
    if ip in CACHE:
        return CACHE[ip]

    result: tuple[str, str] = ("", "未知")
    for query in (_query_ipwho, _query_ipapi):
        found = query(ip)
        if found:
            country, region = found
            if not region:
                region = country or "未知"
            # 国内直接显示省份；境外显示“国家·地区”
            if country in {"中国", "China", "中国大陆"}:
                province = region
            elif country:
                province = f"{country}·{region}" if region != country else country
            else:
                province = region
            result = (country, province)
            break

    CACHE[ip] = result
    return result


def mask_ip(ip: str) -> str:
    """把 IP 打码后展示，保护留言者隐私：112.10.33.7 → 112.10.*.*"""
    ip = (ip or "").strip()
    if not ip:
        return ""
    if is_private(ip):
        return "局域网"
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.*.*"
    # IPv6 只留前两段
    segs = ip.split(":")
    return ":".join(segs[:2]) + ":*"
