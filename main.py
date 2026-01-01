import requests
import xmltodict
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from telegram import Bot

# ================= CONFIG =================
XML_URL = "https://smtm.com.ua/_prices/import-retail-ua-2.xml"
BOT_TOKEN = "5410030533:AAGE_F3l3J4R0yMTj-C2k1U91YKOvgpHvw8"
ADMIN_CHAT_ID = 1199186476
# ========================================

bot = Bot(BOT_TOKEN)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

cache = {
    "products": [],
    "categories": {}
}


def safe_picture(o):
    """
    Безопасно возвращает картинку или None
    """
    pic = o.get("picture")
    if isinstance(pic, list) and len(pic) > 0:
        return pic[0]
    if isinstance(pic, str):
        return pic
    return None


def load_products():
    response = requests.get(XML_URL, timeout=30)
    data = xmltodict.parse(response.text)

    shop = data["yml_catalog"]["shop"]

    # ---------- CATEGORIES ----------
    categories = {}
    categories_raw = shop.get("categories", {}).get("category", [])

    if isinstance(categories_raw, dict):
        categories_raw = [categories_raw]

    for c in categories_raw:
        categories[c["@id"]] = c.get("#text", "Інше")

    # ---------- PRODUCTS (GROUPED) ----------
    groups = {}
    offers = shop.get("offers", {}).get("offer", [])

    if isinstance(offers, dict):
        offers = [offers]

    for o in offers:
        name = o.get("name", "Без назви")
        picture = safe_picture(o)

        if name not in groups:
            groups[name] = {
                "name": name,
                "image": picture,
                "description": o.get("description", ""),
                "category_id": o.get("categoryId"),
                "variants": []
            }

        groups[name]["variants"].append({
            "price": float(o.get("price", 0)),
            "available": o.get("@available") == "true"
        })

    cache["products"] = list(groups.values())
    cache["categories"] = categories


@app.on_event("startup")
def startup():
    load_products()


@app.get("/products")
def get_products():
    return cache["products"]


@app.get("/categories")
def get_categories():
    return cache["categories"]


@app.post("/order")
def order(data: dict):
    total = 0
    text = "🛒 Нове замовлення\n\n"

    for i in data.get("items", []):
        text += f"• {i['name']} — {i['price']} грн\n"
        total += i["price"]

    text += f"\nСума: {total} грн"

    bot.send_message(chat_id=ADMIN_CHAT_ID, text=text)
    return {"ok": True}


@app.post("/event")
def event(e: dict):
    print("EVENT:", e)
    return {"ok": True}
