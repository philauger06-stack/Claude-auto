"""
Telegram bot interface — owner communication channel.
Owner can send tasks, get status updates, and receive daily reports.
"""
import logging

from config.settings import settings

logger = logging.getLogger(__name__)


async def start_bot():
    """Start the Telegram bot. Requires TELEGRAM_BOT_TOKEN to be set."""
    if not settings.telegram_bot_token:
        logger.info("Telegram bot not configured (no TELEGRAM_BOT_TOKEN)")
        return

    try:
        from telegram import Update
        from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
    except ImportError:
        logger.warning("python-telegram-bot not installed")
        return

    async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            f"👋 Hi! I'm {settings.agent_name}, your autonomous AI agent.\n\n"
            "Commands:\n"
            "/status — Current status\n"
            "/morning — Run morning check-in\n"
            "/revenue — Revenue summary\n"
            "/task <description> — Run a task\n"
            "/pipeline — Sales pipeline\n"
            "Or just send me a message and I'll handle it."
        )

    async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
        from agent import memory
        from marketplace.clawmart import get_revenue_summary
        mp = get_revenue_summary()
        today_notes = memory.read_daily_note()
        msg = (
            f"🤖 *{settings.agent_name}* is running\n\n"
            f"💰 Total Marketplace Revenue: ${mp.get('total_revenue', 0):,.2f}\n"
            f"📦 Active Listings: {mp.get('total_listings', 0)}\n"
            f"👥 Active Creators: {mp.get('active_creators', 0)}\n"
            f"🔄 Monthly Recurring: ${mp.get('monthly_recurring', 0):,.2f}\n\n"
            f"📝 Today's notes:\n{today_notes[:500] or '(none yet)'}"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    async def cmd_morning(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text("Running morning check-in...")
        from agent.core import run_morning_checkin
        result = run_morning_checkin()
        await update.message.reply_text(result[:4000])

    async def cmd_revenue(update: Update, context: ContextTypes.DEFAULT_TYPE):
        from marketplace.clawmart import get_revenue_summary
        from products.catalog import get_revenue_summary as pr
        from payments.stripe_handler import get_total_revenue

        mp = get_revenue_summary()
        prod = pr()
        stripe = get_total_revenue()

        msg = (
            f"💰 *Revenue Summary*\n\n"
            f"Stripe Total: ${stripe:,.2f}\n"
            f"Marketplace Commission: ${mp.get('commission_earned', 0):,.2f}\n"
            f"Subscription Revenue: ${mp.get('subscription_revenue', 0):,.2f}\n"
            f"Product Sales: ${prod.get('total_revenue', 0):,.2f}\n"
            f"Monthly Recurring: ${mp.get('monthly_recurring', 0):,.2f}\n\n"
            f"Orders: {mp.get('total_orders', 0)}"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    async def cmd_pipeline(update: Update, context: ContextTypes.DEFAULT_TYPE):
        from sub_agents.remy import get_pipeline_report
        report = get_pipeline_report()
        await update.message.reply_text(f"📊 *Sales Pipeline*\n\n{report}", parse_mode="Markdown")

    async def cmd_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Only allow owner
        if str(update.effective_chat.id) != settings.telegram_owner_chat_id:
            await update.message.reply_text("Unauthorized.")
            return

        task = " ".join(context.args) if context.args else ""
        if not task:
            await update.message.reply_text("Usage: /task <description>")
            return

        await update.message.reply_text(f"Running task: {task}")
        from agent.core import run_task
        result = run_task(task)
        await update.message.reply_text(result[:4000])

    async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle free-form messages as agent tasks (owner only)."""
        if str(update.effective_chat.id) != settings.telegram_owner_chat_id:
            # Non-owners get routed to Iris for support
            from sub_agents.iris import handle_support_ticket
            result = handle_support_ticket(
                update.message.text,
                str(update.effective_chat.id)
            )
            await update.message.reply_text(result["response"][:4000])
            return

        # Owner messages run through the main agent
        await update.message.reply_text("Processing...")
        from agent.core import run_agent
        result, _ = run_agent(update.message.text)
        await update.message.reply_text(result[:4000])

    app_bot = Application.builder().token(settings.telegram_bot_token).build()
    app_bot.add_handler(CommandHandler("start", cmd_start))
    app_bot.add_handler(CommandHandler("status", cmd_status))
    app_bot.add_handler(CommandHandler("morning", cmd_morning))
    app_bot.add_handler(CommandHandler("revenue", cmd_revenue))
    app_bot.add_handler(CommandHandler("pipeline", cmd_pipeline))
    app_bot.add_handler(CommandHandler("task", cmd_task))
    app_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Starting Telegram bot...")
    await app_bot.initialize()
    await app_bot.start()
    await app_bot.updater.start_polling()
    logger.info("Telegram bot running")
