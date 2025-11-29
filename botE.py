from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ConversationHandler,
    ContextTypes, filters
)
from dotenv import load_dotenv
import os

# Load environment values
load_dotenv()
TOKEN = os.getenv("TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

# File storage
IMAGE_DIR = "wedding_images"
VIDEO_DIR = "wedding_videos"
os.makedirs(IMAGE_DIR, exist_ok=True)
os.makedirs(VIDEO_DIR, exist_ok=True)

# Conversation states
SET_NAME, ASK_NAME_IMG, WAIT_PHOTO, ASK_NAME_VID, WAIT_VIDEO = range(5)

# ========= HELPERS =========
def get_sender_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    """Return stored full name or fallback to Telegram name."""
    if context.user_data.get("full_name"):
        return context.user_data["full_name"]

    user = update.effective_user
    if not user:
        return "Unknown"

    # Best available display
    if getattr(user, "full_name", None):
        return user.full_name

    last = (user.last_name or "").strip()
    return f"{user.first_name} {last}".strip() or "Unknown"


# ========= COMMANDS =========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "👋 **Welcome to the Wedding Memories Bot!**\n\n"
        "Use these commands:\n"
        "📸 /sendimage – Upload a wedding image\n"
        "🎥 /sendvideo – Upload a wedding video\n"
        "✍️ /setname – Set your full name"
    )
    await update.message.reply_text(text)


async def setname(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👤 Please enter your full name:")
    return SET_NAME


async def save_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()

    if len(name) < 2:
        await update.message.reply_text("⚠️ Please enter a valid full name:")
        return SET_NAME

    context.user_data["full_name"] = name
    await update.message.reply_text(f"✅ Name saved: {name}\nYou can now use /sendimage or /sendvideo")
    return ConversationHandler.END


# ========= IMAGE FLOW =========
async def start_image_flow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("full_name"):
        await update.message.reply_text("📸 Great! Please send your wedding photo:")
        return WAIT_PHOTO

    await update.message.reply_text("👤 First, please enter your full name:")
    return ASK_NAME_IMG


async def save_name_for_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()

    if len(name) < 2:
        await update.message.reply_text("⚠️ That name is too short. Please enter your full name:")
        return ASK_NAME_IMG

    context.user_data["full_name"] = name
    await update.message.reply_text("✅ Thanks! Now send your wedding photo:")
    return WAIT_PHOTO


async def receive_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text("⚠️ Please send a valid photo.")
        return WAIT_PHOTO

    sender = get_sender_name(update, context)
    photo = update.message.photo[-1]
    file = await photo.get_file()
    save_path = os.path.join(IMAGE_DIR, f"{file.file_unique_id}.jpg")

    await file.download_to_drive(custom_path=save_path)

    # Forward to admin
    await context.bot.send_message(ADMIN_ID, f"📸 New photo from {sender}")
    with open(save_path, "rb") as f:
        await context.bot.send_photo(ADMIN_ID, f)

    await update.message.reply_text("✅ Thank you! Your wedding memory has been saved.")
    return ConversationHandler.END


# ========= VIDEO FLOW =========
async def start_video_flow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("full_name"):
        await update.message.reply_text("🎥 Great! Please send your wedding video:")
        return WAIT_VIDEO

    await update.message.reply_text("👤 First, please enter your full name:")
    return ASK_NAME_VID


async def save_name_for_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()

    if len(name) < 2:
        await update.message.reply_text("⚠️ Please enter a valid full name:")
        return ASK_NAME_VID

    context.user_data["full_name"] = name
    await update.message.reply_text("✅ Thanks! Now send your wedding video:")
    return WAIT_VIDEO


async def receive_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.video:
        await update.message.reply_text("⚠️ Please send a valid video file.")
        return WAIT_VIDEO

    sender = get_sender_name(update, context)
    video = update.message.video
    file = await video.get_file()
    save_path = os.path.join(VIDEO_DIR, f"{file.file_unique_id}.mp4")

    await file.download_to_drive(custom_path=save_path)

    # Forward to admin
    await context.bot.send_message(ADMIN_ID, f"🎥 New video from {sender}")
    with open(save_path, "rb") as f:
        await context.bot.send_video(ADMIN_ID, f)

    await update.message.reply_text("✅ Thank you! Your wedding video has been saved.")
    return ConversationHandler.END


# ========= CANCEL =========
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Cancelled. Start again with /sendimage or /sendvideo.")
    return ConversationHandler.END


# ========= MAIN APP =========
def main():
    app = Application.builder().token(TOKEN).build()

    # Set full name handler
    name_conv = ConversationHandler(
        entry_points=[CommandHandler("setname", setname)],
        states={SET_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_name)]},
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Image handlers
    image_conv = ConversationHandler(
        entry_points=[CommandHandler("sendimage", start_image_flow)],
        states={
            ASK_NAME_IMG: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_name_for_image)],
            WAIT_PHOTO: [MessageHandler(filters.PHOTO, receive_image)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Video handlers
    video_conv = ConversationHandler(
        entry_points=[CommandHandler("sendvideo", start_video_flow)],
        states={
            ASK_NAME_VID: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_name_for_video)],
            WAIT_VIDEO: [MessageHandler(filters.VIDEO, receive_video)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Root commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(name_conv)
    app.add_handler(image_conv)
    app.add_handler(video_conv)

    print("🤖 Wedding Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
