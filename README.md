# PYM — PlanYourMeal

**Plan meals around your budget, shop with a plan, and make hostel cooking easier.**

PYM is a student-focused meal planner for people living alone, in hostels, or in shared accommodation. It helps turn a food budget into a practical weekly or monthly meal schedule, a consolidated grocery list, and a way to keep track of spending.

The Android app is built with React Native and Expo. This repository contains the public website and release information; APK builds are distributed through GitHub Releases.

## Why PYM?

Planning food on a student budget can mean guessing grocery costs, repeating the same meals, or running short before the month ends. PYM brings the plan, estimated costs, and shopping list together so you can make food decisions before you shop.

## Features

### Available in the app

- **Weekly and monthly planning** — Set a food budget and plan meals for the period you choose.
- **Date-by-date timetable** — See what is planned for breakfast, lunch, and dinner, with calorie and protein information.
- **Unified shopping list** — Combine ingredients across planned meals and review estimated item costs before shopping.
- **Editable local prices** — Start with city-level estimates and adjust grocery prices to match your local shops.
- **Personalized dish and recipe suggestions** — Get suggestions based on food preferences, spice level, allergies, and available cooking equipment, including kettle- and induction-friendly setups.
- **Budget tracking and meal swaps** — Record grocery spending and swap a meal while keeping the plan and estimated costs in view.

### On the roadmap

- **Cheaper protein alternatives** with savings and protein comparisons.
- **Pantry-based, quick recipes** built around ingredients you already have.
- **Roommate grocery splitting** for shared shopping.
- **Community grocery prices** contributed by students in nearby areas.

Roadmap items are not available in the app yet; availability can change between releases.

## How it works

1. Choose a weekly or monthly plan and enter your budget.
2. Set your diet and food preferences, cooking setup, and nutrition goals.
3. Review the meal timetable and combined shopping list.
4. Adjust prices for your area, swap meals when needed, and track what you spend.
5. Follow the recipe steps that fit your kitchen and equipment.

## Costs and nutrition

PYM uses ingredient and price data to estimate grocery costs and nutrition values. Actual prices, portions, and nutrition can vary by location, brand, and preparation, so treat the plan as a guide and adjust local prices where needed. Homepage previews are examples and are not live personalized plans.

## Platform and downloads

- **Android:** Download the APK from this repository's **Releases** page. Check each release for its supported Android version and installation instructions.
- **iPhone and other platforms:** Availability depends on the separately hosted PYM web app; see the website for the current link and status.

To publish a new Android build, create a GitHub Release, add a version tag such as `v0.1.0`, and attach the APK. Avoid committing APK binaries, signing keys, or credentials to the Git repository. Keep the Android application ID and signing key consistent between builds so existing users can install updates.

## Website

The static website includes the product overview, feature list, download page, Android install guide, FAQs, contact form, privacy policy, and terms of use. To preview it locally, run this from the website folder:

```bash
python -m http.server 5500
```

Then open <http://localhost:5500>.

The website's release links and app details are configured in `js/config.js`. Replace the example GitHub, web-app, email, and social links with your real destinations before publishing. The web-app link should point to the working PYM web app, not automatically to this marketing site.
