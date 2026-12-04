// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The End User License Agreement shown at sign-up. The same text is on the wiki page
// "User consent and end-user license agreement": change both together, and raise
// EULA_VERSION (and CURRENT_EULA_VERSION on the backend) whenever the text changes.

export const EULA_VERSION = "1.1"
export const EULA_EFFECTIVE = "December 3, 2026"

// A paragraph, or a list of bullet points.
export type EulaBlock = string | string[]

export const EULA_INTRO = "This agreement is between you, the restaurant owner who creates a powr account (or the kitchen manager they invite), and the powr team, a group of Concordia University students who build powr as their SOEN 490 capstone project (\"we\"). Please read it before you accept. By selecting Accept when you create your account, you agree to it."

export const EULA_SECTIONS: { title: string; blocks: EulaBlock[] }[] = [
  {
    title: "1. What powr is",
    blocks: [
      "powr is an ingredient-ordering assistant for independent restaurants. It reads your sales from your point-of-sale (POS) system, turns dish sales into ingredient use through your recipes, forecasts what your kitchen will need, and suggests supplier orders for you to review and approve.",
      "powr is a student project in a free pilot. It is not a commercial product yet, and it may change, be unavailable for periods of time, or stop when the project ends (see section 11).",
    ],
  },
  {
    title: "2. Your account",
    blocks: [
      [
        "The owner who creates the account is responsible for it and for the people they invite.",
        "Owners can invite kitchen managers, who get fewer permissions (for example, they cannot manage the POS connection).",
        "Keep your password private. You are signed out after 24 hours.",
        "Tell us at powrcapstone@gmail.com as soon as you think someone else has used your account.",
      ],
    ],
  },
  {
    title: "3. Your licence to use powr",
    blocks: [
      "We give you a personal, non-exclusive, non-transferable licence to use the hosted powr service to run your restaurant while this agreement is in force. powr's source code is published separately under the MIT License; this agreement covers your use of the hosted service and the data you put in it, not the source code.",
    ],
  },
  {
    title: "4. The data powr reads from your POS",
    blocks: [
      "When you connect your POS (Toast today), you allow powr to read:",
      [
        "your menu: dishes, modifiers and prices;",
        "your sales: the dishes sold on each check, with quantities, prices, modifiers, voids, refunds and dates.",
      ],
      "powr does not collect your customers' names, contact details or payment card details, and it only reads from your POS; it never changes anything in it.",
      "You also enter data yourself: recipes, ingredients, vendors, pack sizes, prices, your restaurant's address and the people on your account.",
    ],
  },
  {
    title: "5. How we use your data",
    blocks: [
      [
        "Only to give you powr's features for your own restaurant: forecasts, ingredient needs, recommended orders and the dashboard.",
        "We never sell your data, never show it to another restaurant, and never use it to train forecasts for another restaurant.",
        "Inside the team, only the people who run the service and fix problems can access it, and only for that purpose.",
        "If we write about the project (for example, in our course report), we only use figures that cannot identify your restaurant, unless you agree in writing.",
      ],
    ],
  },
  {
    title: "6. Your POS keys",
    blocks: [
      "Your POS client secret and the access token we get with it are encrypted when stored, are never shown again after you save them, and are never written to our logs. You can disconnect your POS at any time from Settings.",
    ],
  },
  {
    title: "7. Forecasts and recommended orders are suggestions",
    blocks: [
      "Forecasts can be wrong. Holidays, weather, events, menu changes, missing or late POS data and plain chance can all make your real needs different from the forecast.",
      [
        "powr never places an order on its own. You or your kitchen manager review, change and approve every order.",
        "You stay responsible for what you buy, for your stock and for food safety.",
      ],
    ],
  },
  {
    title: "8. How long we keep your data, and deleting it",
    blocks: [
      [
        "We keep your data while your account is open.",
        "Disconnecting your POS stops all new imports and removes the connection. Sales already imported stay in powr so your history and forecasts keep working, unless you ask us to delete them.",
        "To delete your restaurant's data, email powrcapstone@gmail.com from the owner's email address. Within 30 days we delete your restaurant and everything linked to it: sales, menu, recipes, ingredients, vendors, orders and the people's access to it, and we confirm by email.",
        "Copies in our hosting provider's backups are erased when those backups expire.",
      ],
    ],
  },
  {
    title: "9. Where your data is stored, and security",
    blocks: [
      "powr runs on cloud providers (Render for the server, Neon for the database and Vercel for the website), which may store data outside Canada. We protect your data with encryption in transit, separate data for each restaurant, encrypted POS keys and hashed passwords. No system is perfectly secure: if a security incident affects your data, we will tell you without undue delay.",
    ],
  },
  {
    title: "10. Acceptable use",
    blocks: [
      "Do not try to reach another restaurant's data, get around powr's security, overload the service, or use powr in a way that breaks the law or your POS provider's terms.",
    ],
  },
  {
    title: "11. Ending this agreement",
    blocks: [
      [
        "You can stop using powr at any time and ask us to delete your data (section 8).",
        "We may suspend an account that breaks section 10.",
        "If the pilot or the project ends, we will tell you at least 30 days before, send you a copy of your data if you ask, and then delete it.",
      ],
    ],
  },
  {
    title: "12. No warranty",
    blocks: [
      "powr is provided \"as is\" and \"as available\", without any warranty, including that it will be accurate, always available or free of errors.",
    ],
  },
  {
    title: "13. Limitation of liability",
    blocks: [
      "To the fullest extent the law allows, the powr team, its contributors and Concordia University are not liable for lost sales or profits, food waste or spoilage, stock-outs, over-ordering, supplier fees or any other indirect loss that comes from using powr or relying on its forecasts and recommended orders. Nothing in this agreement limits a right that the law does not allow to be limited.",
    ],
  },
  {
    title: "14. Changes to this agreement",
    blocks: [
      "We record which version of this agreement each person accepted. If we change it, we will email account owners at least 14 days before the new version applies and ask everyone to accept it. If you do not agree, you can stop using powr and ask us to delete your data.",
    ],
  },
  {
    title: "15. Law and contact",
    blocks: [
      "This agreement is governed by the laws of the Province of Quebec and the federal laws of Canada that apply there.",
      "Questions, requests and notices: powrcapstone@gmail.com.",
    ],
  },
]
