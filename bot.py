import asyncio
import logging
import time
from collections import deque
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import ChatPermissions, Message

from config import config
from spam_guard import SpamGuard

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
)
log = logging.getLogger(__name__)

bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()
router = Router()
guard = SpamGuard(max_msgs=config.MAX_MESSAGES, window=config.WINDOW_SECONDS)

_channel_post_times: deque[float] = deque()


async def _delete(msg: Message) -> None:
    try:
        await msg.delete()
    except Exception as e:
        log.warning("delete failed: %s", e)


async def _mute(chat_id: int, user_id: int, seconds: int) -> None:
    until = datetime.now() + timedelta(seconds=seconds)
    try:
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=user_id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until,
        )
        log.info("muted %d for %ds in %d", user_id, seconds, chat_id)
    except Exception as e:
        log.error("mute failed %d: %s", user_id, e)


async def _demote_and_ban(chat_id: int, user_id: int, reason: str) -> None:
    try:
        await bot.promote_chat_member(
            chat_id=chat_id,
            user_id=user_id,
            can_manage_chat=False,
            can_post_messages=False,
            can_edit_messages=False,
            can_delete_messages=False,
            can_restrict_members=False,
            can_invite_users=False,
            can_pin_messages=False,
            can_promote_members=False,
        )
        log.info("demoted %d in %d", user_id, chat_id)
    except Exception as e:
        log.warning("demote skipped for %d: %s", user_id, e)

    try:
        await bot.ban_chat_member(chat_id=chat_id, user_id=user_id, revoke_messages=True)
        log.info("banned %d: %s", user_id, reason)
    except Exception as e:
        log.error("ban failed %d: %s", user_id, e)


async def _alert_owners(text: str) -> None:
    for uid in config.TRUSTED_IDS:
        try:
            await bot.send_message(uid, text)
        except Exception:
            pass


def _username(msg: Message) -> str:
    u = msg.from_user
    return f"@{u.username}" if u and u.username else str(u.id if u else "unknown")


def _require_reply(msg: Message) -> int | None:
    t = msg.reply_to_message
    return t.from_user.id if t and t.from_user else None


@router.message(F.chat.id == config.GROUP_ID)
async def on_comment(msg: Message) -> None:
    if not msg.from_user or msg.from_user.id in config.TRUSTED_IDS:
        return

    user_id = msg.from_user.id
    text = msg.text or msg.caption or ""
    is_rate_limited, count = guard.record(user_id)
    has_links = guard.has_links(text)

    if not is_rate_limited and not has_links:
        return

    await _delete(msg)
    violations = guard.add_violation(user_id)
    username = _username(msg)

    if has_links or violations >= config.BAN_AFTER_VIOLATIONS:
        reason = "links" if has_links else f"flood ({count} msg / {config.WINDOW_SECONDS}s)"
        await _demote_and_ban(config.GROUP_ID, user_id, reason)
        await _demote_and_ban(config.CHANNEL_ID, user_id, reason)
        guard.reset(user_id)
        try:
            await bot.send_message(config.GROUP_ID, f"{username} banned. reason: {reason}")
        except Exception:
            pass
    else:
        mute_secs = config.MUTE_SECONDS * violations
        await _mute(config.GROUP_ID, user_id, mute_secs)
        try:
            await bot.send_message(
                config.GROUP_ID,
                f"{username} warning {violations}/{config.BAN_AFTER_VIOLATIONS}. "
                f"mute {mute_secs // 60} min.",
            )
        except Exception:
            pass


@router.channel_post(F.chat.id == config.CHANNEL_ID)
async def on_channel_post(msg: Message) -> None:
    now = time.time()
    while _channel_post_times and _channel_post_times[0] < now - 60:
        _channel_post_times.popleft()
    _channel_post_times.append(now)

    if len(_channel_post_times) > config.CHANNEL_FLOOD_THRESHOLD:
        await _alert_owners(
            f"flood alert: {len(_channel_post_times)} posts/min in channel {config.CHANNEL_ID}"
        )


@router.message(Command("promote"), F.chat.id == config.GROUP_ID)
async def cmd_promote(msg: Message) -> None:
    if not msg.from_user or msg.from_user.id not in config.TRUSTED_IDS:
        return
    uid = _require_reply(msg)
    if not uid:
        await msg.reply("reply to a user message")
        return
    try:
        await bot.promote_chat_member(
            chat_id=config.CHANNEL_ID,
            user_id=uid,
            can_manage_chat=False,
            can_post_messages=True,
            can_edit_messages=False,
            can_delete_messages=False,
            can_restrict_members=False,
            can_invite_users=False,
            can_pin_messages=False,
            can_promote_members=False,
        )
        log.info("promoted (post-only) %d", uid)
        await msg.reply(f"{uid} can now post in the channel")
    except Exception as e:
        await msg.reply(f"error: {e}")


@router.message(Command("demote"), F.chat.id == config.GROUP_ID)
async def cmd_demote(msg: Message) -> None:
    if not msg.from_user or msg.from_user.id not in config.TRUSTED_IDS:
        return
    uid = _require_reply(msg)
    if not uid:
        await msg.reply("reply to a user message")
        return
    try:
        await bot.promote_chat_member(
            chat_id=config.CHANNEL_ID,
            user_id=uid,
            can_manage_chat=False,
            can_post_messages=False,
            can_edit_messages=False,
            can_delete_messages=False,
            can_restrict_members=False,
            can_invite_users=False,
            can_pin_messages=False,
            can_promote_members=False,
        )
        log.info("demoted %d", uid)
        await msg.reply(f"{uid} demoted")
    except Exception as e:
        await msg.reply(f"error: {e}")


@router.message(Command("whitelist"), F.chat.id == config.GROUP_ID)
async def cmd_whitelist(msg: Message) -> None:
    if not msg.from_user or msg.from_user.id not in config.TRUSTED_IDS:
        return
    uid = _require_reply(msg)
    if not uid:
        await msg.reply("reply to a user message")
        return
    config.TRUSTED_IDS.add(uid)
    guard.reset(uid)
    await msg.reply(f"{uid} added to whitelist")


@router.message(Command("unban"), F.chat.id == config.GROUP_ID)
async def cmd_unban(msg: Message) -> None:
    if not msg.from_user or msg.from_user.id not in config.TRUSTED_IDS:
        return
    uid = _require_reply(msg)
    if not uid:
        await msg.reply("reply to a user message")
        return
    try:
        await bot.unban_chat_member(config.GROUP_ID, uid)
        await bot.unban_chat_member(config.CHANNEL_ID, uid)
        guard.reset(uid)
        await msg.reply(f"{uid} unbanned")
    except Exception as e:
        await msg.reply(f"error: {e}")


@router.message(Command("stats"), F.chat.id == config.GROUP_ID)
async def cmd_stats(msg: Message) -> None:
    if not msg.from_user or msg.from_user.id not in config.TRUSTED_IDS:
        return
    await msg.reply(
        f"limit: {guard.max_msgs} msg / {guard.window}s\n"
        f"mute: {config.MUTE_SECONDS}s x violations\n"
        f"ban after: {config.BAN_AFTER_VIOLATIONS} violations\n"
        f"channel posts/min: {len(_channel_post_times)}\n"
        f"commands: /promote /demote /whitelist /unban /stats"
    )


dp.include_router(router)


async def main() -> None:
    log.info("bot started")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
