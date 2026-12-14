"""Drive one model's driver against real earbuds, for confirming settings on hardware.

Usage (Windows, from the repo root, inside the pdm environment):
  pdm run python scripts/debug/live_check.py <MAC> dump
  pdm run python scripts/debug/live_check.py <MAC> set <group> <prop> <value>
  pdm run python scripts/debug/live_check.py <MAC> watch <seconds>

`dump` starts the driver and prints every property it published as JSON.
`set` starts the driver, sets one property through its handler, stops it, then starts a fresh
driver and prints the property as the earbuds now report it. `watch` keeps the driver running
and prints every property change, for checks where someone handles the earbuds. Add -v for the frames sent and
received. The driver defaults to FreeBuds Neo; pass --driver <class name> for another model.
"""
import argparse
import asyncio
import json
import logging
import sys

from openfreebuds.driver.huawei.driver import per_model


async def _started(driver_cls, address):
    driver = driver_cls(address)
    await driver.start()
    return driver


async def dump(driver_cls, address):
    driver = await _started(driver_cls, address)
    try:
        print(json.dumps(await driver.get_property(None, None), indent=1, default=str))
        report = await driver.get_health_report()
        failed = [h for h in report.get("handlers", []) if not h.get("success", True)]
        if failed:
            print("handlers that failed to init:", json.dumps(failed, default=str), file=sys.stderr)
    finally:
        await driver.stop()


async def set_and_read_back(driver_cls, address, group, prop, value):
    driver = await _started(driver_cls, address)
    try:
        before = await driver.get_property(group, prop)
        await driver.set_property(group, prop, value)
        await asyncio.sleep(2.0)  # let the handler's own refresh finish before stopping
    finally:
        await driver.stop()
    await asyncio.sleep(1.0)
    driver = await _started(driver_cls, address)
    try:
        after = await driver.get_property(group, prop)
    finally:
        await driver.stop()
    print(json.dumps({"group": group, "prop": prop, "before": before, "requested": value,
                      "read_back": after, "stuck": str(after) == str(value)}, default=str))


def _flat(props):
    flat = {}
    for group, values in (props or {}).items():
        if isinstance(values, dict):
            for prop, value in values.items():
                flat[(group, prop)] = json.dumps(value, default=str)
        else:
            flat[(group, None)] = json.dumps(values, default=str)
    return flat


async def watch(driver_cls, address, seconds):
    driver = await _started(driver_cls, address)
    try:
        last = _flat(await driver.get_property(None, None))
        print(json.dumps({"watching_seconds": seconds}), flush=True)
        loop = asyncio.get_running_loop()
        start = loop.time()
        while loop.time() - start < seconds:
            await asyncio.sleep(0.5)
            now = _flat(await driver.get_property(None, None))
            for key in sorted(set(last) | set(now), key=str):
                if last.get(key) != now.get(key):
                    print(json.dumps({"t": round(loop.time() - start, 1), "group": key[0], "prop": key[1],
                                      "from": last.get(key), "to": now.get(key)}), flush=True)
            last = now
    finally:
        await driver.stop()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("address")
    parser.add_argument("action", choices=["dump", "set", "watch"])
    parser.add_argument("args", nargs="*")
    parser.add_argument("--driver", default="OfbDriverHuaweiNeo")
    parser.add_argument("-v", action="store_true")
    opts = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if opts.v else logging.WARNING, stream=sys.stderr)
    driver_cls = getattr(per_model, opts.driver)
    if opts.action == "dump":
        asyncio.run(dump(driver_cls, opts.address))
    elif opts.action == "watch":
        asyncio.run(watch(driver_cls, opts.address, float(opts.args[0]) if opts.args else 120.0))
    else:
        group, prop, value = opts.args
        asyncio.run(set_and_read_back(driver_cls, opts.address, group, prop, value))


if __name__ == "__main__":
    main()
