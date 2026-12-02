import asyncio
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import City, CityIngredientPrice, Ingredient, Recipe, RecipeIngredient

INGREDIENTS = (
    ("atta", "Whole-wheat atta", "grains", "g", "0.045", "3.64", "0.106"),
    ("rice", "Regular rice", "grains", "g", "0.055", "3.60", "0.070"),
    ("basmati_rice", "Basmati rice", "grains", "g", "0.110", "3.60", "0.070"),
    ("toor_dal", "Toor dal", "pulses", "g", "0.145", "3.35", "0.225"),
    ("moong_dal", "Moong dal", "pulses", "g", "0.125", "3.47", "0.240"),
    ("masoor_dal", "Masoor dal", "pulses", "g", "0.105", "3.52", "0.250"),
    ("rajma", "Rajma", "pulses", "g", "0.135", "3.33", "0.240"),
    ("chole", "Chickpeas", "pulses", "g", "0.105", "3.64", "0.190"),
    ("poha", "Flattened rice", "grains", "g", "0.060", "3.50", "0.070"),
    ("oats", "Rolled oats", "grains", "g", "0.180", "3.89", "0.169"),
    ("besan", "Gram flour", "grains", "g", "0.090", "3.87", "0.220"),
    ("suji", "Semolina", "grains", "g", "0.055", "3.60", "0.120"),
    ("bread", "Whole-wheat bread", "grains", "g", "0.110", "2.50", "0.090"),
    ("egg", "Egg", "dairy_protein", "pcs", "7.00", "72", "6.30"),
    ("paneer", "Paneer", "dairy_protein", "g", "0.420", "2.65", "0.180"),
    ("soya_chunks", "Soya chunks", "dairy_protein", "g", "0.180", "3.45", "0.520"),
    ("chicken", "Chicken breast", "dairy_protein", "g", "0.360", "1.65", "0.310"),
    ("curd", "Curd", "dairy_protein", "g", "0.090", "0.610", "0.035"),
    ("milk", "Milk", "dairy_protein", "ml", "0.065", "0.610", "0.032"),
    ("banana", "Banana", "produce", "pcs", "6.00", "105", "1.30"),
    ("potato", "Potato", "produce", "g", "0.035", "0.770", "0.020"),
    ("onion", "Onion", "produce", "g", "0.045", "0.400", "0.011"),
    ("tomato", "Tomato", "produce", "g", "0.050", "0.180", "0.009"),
    ("spinach", "Spinach", "produce", "g", "0.080", "0.230", "0.029"),
    ("green_chilli", "Green chilli", "produce", "g", "0.120", "0.400", "0.020"),
    ("ginger", "Ginger", "produce", "g", "0.180", "0.800", "0.018"),
    ("garlic", "Garlic", "produce", "g", "0.160", "1.49", "0.064"),
    ("carrot", "Carrot", "produce", "g", "0.055", "0.410", "0.009"),
    ("peas", "Green peas", "produce", "g", "0.140", "0.810", "0.054"),
    ("capsicum", "Capsicum", "produce", "g", "0.090", "0.200", "0.010"),
    ("cabbage", "Cabbage", "produce", "g", "0.040", "0.250", "0.013"),
    ("cucumber", "Cucumber", "produce", "g", "0.045", "0.150", "0.007"),
    ("lemon", "Lemon", "produce", "pcs", "4.00", "17", "0.600"),
    ("peanuts", "Peanuts", "pulses", "g", "0.160", "5.67", "0.260"),
    ("peanut_butter", "Peanut butter", "dairy_protein", "g", "0.300", "5.88", "0.250"),
    ("mustard_oil", "Mustard oil", "spices", "ml", "0.180", "8.84", "0"),
    ("ghee", "Ghee", "dairy_protein", "g", "0.650", "8.76", "0"),
    ("butter", "Butter", "dairy_protein", "g", "0.550", "7.17", "0.009"),
    ("salt", "Salt", "spices", "g", "0.020", "0", "0"),
    ("turmeric", "Turmeric powder", "spices", "g", "0.300", "3.12", "0.096"),
    ("cumin", "Cumin seeds", "spices", "g", "0.420", "3.75", "0.178"),
    ("coriander_powder", "Coriander powder", "spices", "g", "0.250", "2.98", "0.125"),
    ("garam_masala", "Garam masala", "spices", "g", "0.500", "3.80", "0.140"),
    ("red_chilli_powder", "Red chilli powder", "spices", "g", "0.350", "2.82", "0.130"),
    ("mustard_seeds", "Mustard seeds", "spices", "g", "0.250", "5.08", "0.260"),
    ("curry_leaves", "Curry leaves", "produce", "g", "0.150", "1.08", "0.066"),
    ("hing", "Hing", "spices", "g", "1.200", "3.30", "0.040"),
    ("tea", "Tea leaves", "spices", "g", "0.650", "3.80", "0.200"),
    ("jaggery", "Jaggery", "grains", "g", "0.090", "3.83", "0.040"),
    ("noodles", "Instant noodles", "grains", "g", "0.150", "4.40", "0.100"),
)

# Each ingredient amount uses the ingredient's listed unit; nutrient values are per unit.
RECIPES = (
    ("masala_oats", "Masala Oats", "veg", ("kettle_only", "induction"), ("spicy", "simple"), "breakfast", 12, (("oats", 60), ("onion", 30), ("tomato", 40), ("peas", 25), ("mustard_oil", 5), ("salt", 1), ("turmeric", 1), ("cumin", 1)), ("Simmer oats and vegetables with water until soft.", "Finish with salt and a pinch of spice.")),
    ("poha_with_peanuts", "Poha with Peanuts", "veg", ("induction", "full_kitchen"), ("simple", "spicy"), "breakfast", 18, (("poha", 80), ("peanuts", 12), ("onion", 25), ("potato", 35), ("mustard_oil", 5), ("mustard_seeds", 1), ("turmeric", 1), ("lemon", 0.25)), ("Rinse poha briefly and let it soften.", "Temper mustard seeds, cook vegetables, then fold in poha and lemon.")),
    ("besan_chilla", "Besan Chilla", "veg", ("induction", "full_kitchen"), ("spicy", "simple"), "breakfast", 20, (("besan", 65), ("onion", 20), ("tomato", 25), ("green_chilli", 2), ("mustard_oil", 5), ("salt", 1), ("cumin", 1)), ("Mix besan with water, chopped vegetables, and seasoning.", "Cook thin pancakes on a lightly oiled pan until golden on both sides.")),
    ("egg_bhurji_roti", "Egg Bhurji with Roti", "eggetarian", ("induction", "full_kitchen"), ("spicy",), "breakfast", 22, (("egg", 2), ("atta", 60), ("onion", 25), ("tomato", 30), ("mustard_oil", 5), ("green_chilli", 2), ("salt", 1)), ("Knead atta with water and cook two rotis.", "Scramble eggs with onion, tomato, chilli, and seasoning.")),
    ("dal_khichdi", "Comfort Dal Khichdi", "veg", ("induction", "full_kitchen"), ("simple",), "lunch", 30, (("rice", 65), ("moong_dal", 35), ("onion", 20), ("tomato", 25), ("ghee", 5), ("turmeric", 1), ("salt", 2), ("cumin", 1)), ("Rinse rice and dal, then add vegetables and water.", "Cook covered until soft; finish with cumin and ghee.")),
    ("soya_bhurji", "Soya Bhurji", "veg", ("kettle_only", "induction"), ("spicy",), "lunch", 20, (("soya_chunks", 35), ("onion", 25), ("tomato", 35), ("mustard_oil", 5), ("green_chilli", 2), ("coriander_powder", 1), ("salt", 1)), ("Soak soya chunks in hot water and squeeze dry.", "Crumble and cook with onion, tomato, spices, and a splash of water.")),
    ("rajma_chawal", "Rajma Chawal", "veg", ("induction", "full_kitchen"), ("simple", "spicy"), "lunch", 35, (("rajma", 55), ("rice", 70), ("onion", 30), ("tomato", 45), ("mustard_oil", 5), ("garam_masala", 1), ("salt", 2)), ("Use pre-soaked or pre-cooked rajma and simmer with onion-tomato masala.", "Serve with freshly cooked rice.")),
    ("chole_rice", "Chole Rice", "veg", ("induction", "full_kitchen"), ("spicy",), "lunch", 30, (("chole", 60), ("rice", 65), ("onion", 25), ("tomato", 40), ("mustard_oil", 5), ("coriander_powder", 2), ("garam_masala", 1), ("salt", 2)), ("Simmer cooked chickpeas with onion, tomato, and spices.", "Serve hot with rice.")),
    ("curd_rice", "Cooling Curd Rice", "veg", ("kettle_only", "induction"), ("simple",), "lunch", 15, (("rice", 75), ("curd", 100), ("mustard_seeds", 1), ("curry_leaves", 2), ("mustard_oil", 3), ("salt", 1)), ("Cook rice until soft and let it cool slightly.", "Fold in curd and salt; add a quick mustard-seed tempering.")),
    ("paneer_bhurji", "Paneer Bhurji", "veg", ("induction", "full_kitchen"), ("spicy",), "dinner", 20, (("paneer", 100), ("onion", 30), ("tomato", 40), ("capsicum", 25), ("mustard_oil", 5), ("turmeric", 1), ("garam_masala", 1)), ("Crumble paneer and chop the vegetables.", "Cook vegetables with spices, fold in paneer, and heat through.")),
    ("aloo_paratha", "Aloo Paratha", "veg", ("induction", "full_kitchen"), ("simple",), "breakfast", 28, (("atta", 90), ("potato", 100), ("onion", 15), ("mustard_oil", 6), ("cumin", 1), ("salt", 2)), ("Boil and mash potato with onion and cumin.", "Fill atta dough, roll gently, and toast with a little oil.")),
    ("vegetable_upma", "Vegetable Upma", "veg", ("induction", "full_kitchen"), ("simple",), "breakfast", 22, (("suji", 65), ("carrot", 25), ("peas", 20), ("onion", 20), ("mustard_seeds", 1), ("mustard_oil", 4), ("salt", 1)), ("Dry-toast suji; temper seeds and cook chopped vegetables.", "Add water and salt, then stir in suji until fluffy.")),
    ("banana_peanut_oats", "Banana Peanut Oats", "veg", ("kettle_only",), ("sweet", "simple"), "breakfast", 8, (("oats", 55), ("milk", 150), ("banana", 1), ("peanut_butter", 12)), ("Soak or microwave oats with milk until creamy.", "Top with sliced banana and peanut butter.")),
    ("egg_sandwich", "Masala Egg Sandwich", "eggetarian", ("kettle_only", "induction"), ("spicy",), "snack", 12, (("bread", 70), ("egg", 1), ("onion", 15), ("tomato", 20), ("butter", 4), ("salt", 1)), ("Boil or scramble the egg and chop the vegetables.", "Layer on bread, season, and toast if a pan is available.")),
    ("moong_chilla", "Moong Dal Chilla", "veg", ("induction", "full_kitchen"), ("simple", "spicy"), "breakfast", 25, (("moong_dal", 65), ("onion", 20), ("spinach", 15), ("green_chilli", 2), ("mustard_oil", 4), ("salt", 1)), ("Soak moong dal and blend with water and seasoning.", "Pour batter into a pan and cook with onion and spinach.")),
    ("palak_dal_rice", "Palak Dal with Rice", "veg", ("induction", "full_kitchen"), ("simple",), "lunch", 30, (("toor_dal", 45), ("spinach", 50), ("rice", 60), ("tomato", 25), ("mustard_oil", 4), ("turmeric", 1), ("hing", 0.2), ("salt", 2)), ("Cook dal with turmeric until soft and stir in chopped spinach.", "Add a tomato tempering and serve with rice.")),
    ("vegetable_pulao", "One-Pot Vegetable Pulao", "veg", ("induction", "full_kitchen"), ("simple",), "dinner", 28, (("basmati_rice", 75), ("carrot", 25), ("peas", 25), ("capsicum", 20), ("onion", 20), ("ghee", 4), ("garam_masala", 1), ("salt", 1)), ("Saute onion and vegetables with garam masala.", "Add rinsed rice and water; cover and cook until fluffy.")),
    ("lemon_rice", "Tangy Lemon Rice", "veg", ("kettle_only", "induction"), ("simple",), "lunch", 15, (("rice", 75), ("peanuts", 10), ("lemon", 0.5), ("mustard_seeds", 1), ("curry_leaves", 2), ("mustard_oil", 4), ("turmeric", 1)), ("Use cooked rice and warm it in a pan or heat-safe bowl.", "Temper seeds and curry leaves, stir through rice, peanuts, and lemon.")),
    ("tomato_egg_curry", "Tomato Egg Curry with Rice", "eggetarian", ("induction", "full_kitchen"), ("spicy",), "dinner", 28, (("egg", 2), ("rice", 65), ("tomato", 70), ("onion", 25), ("mustard_oil", 5), ("coriander_powder", 1), ("red_chilli_powder", 1)), ("Boil eggs and cook rice.", "Simmer tomato-onion masala with water, then add eggs and seasoning.")),
    ("chicken_rice_bowl", "Chicken Rice Bowl", "non_veg", ("induction", "full_kitchen"), ("spicy", "simple"), "dinner", 30, (("chicken", 120), ("rice", 70), ("onion", 20), ("tomato", 30), ("curd", 25), ("mustard_oil", 5), ("garam_masala", 1)), ("Marinate chicken briefly with curd and spices.", "Cook chicken fully with onion and tomato; serve over rice.")),
    ("chicken_pulao", "Quick Chicken Pulao", "non_veg", ("induction", "full_kitchen"), ("simple",), "lunch", 35, (("chicken", 100), ("basmati_rice", 70), ("peas", 20), ("onion", 25), ("mustard_oil", 5), ("cumin", 1), ("salt", 2)), ("Brown onion and chicken with cumin until the chicken is cooked through.", "Add rice, peas, and water; cover until the rice is tender.")),
    ("paneer_besan_chilla", "Paneer Besan Chilla", "veg", ("induction", "full_kitchen"), ("spicy",), "breakfast", 22, (("besan", 50), ("paneer", 40), ("onion", 15), ("tomato", 15), ("mustard_oil", 4), ("salt", 1)), ("Make a pourable besan batter and crumble paneer into it.", "Cook with vegetables as a thick savory pancake.")),
    ("upgraded_maggi_egg", "Upgraded Veggie Egg Noodles", "eggetarian", ("kettle_only", "induction"), ("spicy",), "snack", 12, (("noodles", 70), ("egg", 1), ("carrot", 20), ("capsicum", 20), ("onion", 15), ("mustard_oil", 3)), ("Cook noodles with chopped vegetables using the packet method.", "Add a boiled or scrambled egg for extra protein.")),
    ("warm_milk_oats", "Warm Milk Oats with Jaggery", "veg", ("kettle_only",), ("sweet",), "snack", 8, (("oats", 40), ("milk", 180), ("jaggery", 8), ("banana", 0.5)), ("Heat milk and oats together until creamy.", "Sweeten lightly with jaggery and add banana.")),
    ("masala_chai_peanuts", "Masala Chai and Peanuts", "veg", ("kettle_only", "induction"), ("sweet", "simple"), "snack", 10, (("milk", 100), ("tea", 2), ("jaggery", 5), ("peanuts", 15)), ("Brew tea with milk, water, and jaggery.", "Serve with a small portion of roasted peanuts.")),
    ("jaggery_peanut_bites", "Jaggery Peanut Bites", "veg", ("induction", "full_kitchen"), ("sweet",), "snack", 15, (("peanuts", 25), ("jaggery", 12)), ("Warm jaggery with a teaspoon of water until syrupy.", "Stir in peanuts, cool slightly, and shape into small bites.")),
    ("cucumber_curd_bowl", "Cucumber Curd Bowl", "veg", ("kettle_only",), ("simple",), "snack", 6, (("curd", 120), ("cucumber", 80), ("cumin", 1), ("salt", 1)), ("Dice cucumber and stir into chilled curd.", "Season with roasted cumin and salt.")),
    ("egg_curry_roti", "Simple Egg Curry with Roti", "eggetarian", ("induction", "full_kitchen"), ("spicy",), "dinner", 28, (("egg", 2), ("atta", 55), ("onion", 25), ("tomato", 40), ("mustard_oil", 5), ("turmeric", 1), ("red_chilli_powder", 1)), ("Boil eggs and cook rotis from atta dough.", "Simmer eggs in a simple onion-tomato gravy.")),
    ("masoor_dal_roti", "Masoor Dal and Roti", "veg", ("induction", "full_kitchen"), ("simple",), "dinner", 28, (("masoor_dal", 55), ("atta", 50), ("tomato", 25), ("onion", 15), ("mustard_oil", 4), ("turmeric", 1), ("salt", 2)), ("Simmer masoor dal with tomato, turmeric, and water until tender.", "Temper lightly and serve with freshly cooked rotis.")),
    ("soya_pulao", "High-Protein Soya Pulao", "veg", ("induction", "full_kitchen"), ("spicy", "simple"), "lunch", 25, (("soya_chunks", 30), ("rice", 65), ("peas", 20), ("onion", 20), ("mustard_oil", 4), ("garam_masala", 1), ("salt", 1)), ("Soak and squeeze soya chunks; saute with onion and peas.", "Add rice, water, and seasoning, then cook covered.")),
)

CITIES = (
    ("delhi", "Delhi", "1.000"),
    ("mumbai", "Mumbai", "1.180"),
    ("bengaluru", "Bengaluru", "1.100"),
    ("pune", "Pune", "1.060"),
    ("amritsar", "Amritsar", "0.920"),
    ("chandigarh", "Chandigarh", "0.980"),
    ("jaipur", "Jaipur", "0.940"),
    ("kota", "Kota", "0.900"),
    ("hyderabad", "Hyderabad", "1.020"),
    ("lucknow", "Lucknow", "0.930"),
)


async def seed_catalog(session: AsyncSession) -> None:
    ingredient_ids: dict[str, int] = {}
    ingredient_models: dict[str, Ingredient] = {}
    for ingredient_id, row in enumerate(INGREDIENTS, start=1):
        slug, name, category, unit, price, calories, protein = row
        ingredient = Ingredient(
            id=ingredient_id,
            slug=slug,
            name=name,
            category=category,
            unit=unit,
            base_price_per_unit=Decimal(price),
            calories_per_unit=Decimal(calories),
            protein_per_unit=Decimal(protein),
            is_active=True,
        )
        ingredient_ids[slug] = ingredient_id
        ingredient_models[slug] = ingredient
        await session.merge(ingredient)

    for recipe_id, row in enumerate(RECIPES, start=1):
        slug, name, diet_type, setups, tastes, slot, prep, ingredient_rows, steps = row
        recipe = Recipe(
            id=recipe_id,
            slug=slug,
            name=name,
            diet_type=diet_type,
            cooking_setups=list(setups),
            taste_tags=list(tastes),
            meal_slot=slot,
            prep_minutes=prep,
            utensils=["bowl", "spoon"] if "kettle_only" in setups else ["pan", "spatula"],
            steps=list(steps),
            is_active=True,
        )
        await session.merge(recipe)
        for ingredient_slug, quantity in ingredient_rows:
            await session.merge(
                RecipeIngredient(
                    recipe_id=recipe_id,
                    ingredient_id=ingredient_ids[ingredient_slug],
                    quantity=Decimal(str(quantity)),
                )
            )

    for city_id, (slug, name, multiplier) in enumerate(CITIES, start=1):
        await session.merge(
            City(
                id=city_id,
                slug=slug,
                name=name,
                price_multiplier=Decimal(multiplier),
            )
        )
        for ingredient_slug, ingredient in ingredient_models.items():
            city_price = (ingredient.base_price_per_unit * Decimal(multiplier)).quantize(
                Decimal("0.0001")
            )
            await session.merge(
                CityIngredientPrice(
                    city_id=city_id,
                    ingredient_id=ingredient_ids[ingredient_slug],
                    price_per_unit=city_price,
                )
            )

    await session.flush()
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        for table_name in ("ingredients", "recipes", "cities"):
            await session.execute(
                text(
                    "SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                    f"(SELECT MAX(id) FROM {table_name}), true)"
                ),
                {"table_name": table_name},
            )
    await session.commit()


async def main() -> None:
    from app.db.session import SessionLocal, engine

    async with SessionLocal() as session:
        await seed_catalog(session)
    await engine.dispose()
    print(
        f"Seeded {len(INGREDIENTS)} ingredients, {len(RECIPES)} recipes, "
        f"and {len(CITIES)} city price profiles."
    )


if __name__ == "__main__":
    asyncio.run(main())
