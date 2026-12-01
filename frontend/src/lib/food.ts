// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// An ingredient's picture from the catalog below, until one is uploaded (Vendors, or when it is
// created in Menu Mapping; see FoodPicture): an emoji,
// which Windows draws as Fluent Emoji (the style picked in docs/design/brand), and a kind that
// sets the tile colour. Unknown ingredients get their first letter on a neutral tile.

export type FoodKind = 'meat' | 'dairy' | 'produce' | 'pantry'

export type Food = { picture: string; kind: FoodKind }

// The picture catalog: the first match wins, so specific names come before general ones
// ("grape leaves" before "grape", "black pepper" before "pepper").
const FOODS: [match: RegExp, picture: string, kind: FoodKind][] = [
  // Meat and fish
  [/chicken/i, '🍗', 'meat'],
  [/lamb/i, '🍖', 'meat'],
  [/beef|steak|veal/i, '🥩', 'meat'],
  [/pork|bacon|ham\b|sausage|loukaniko/i, '🥓', 'meat'],
  [/shrimp|prawn/i, '🦐', 'meat'],
  [/octopus|calamari|squid/i, '🐙', 'meat'],
  [/fish|salmon|cod|tuna|sea bass|branzino|bream/i, '🐟', 'meat'],
  // Dairy and eggs
  [/feta|cheese|kasseri|halloumi|mozzarella|parmesan/i, '🧀', 'dairy'],
  [/yogurt|tzatziki/i, '🥣', 'dairy'],
  // Before egg: eggplant contains "egg".
  [/eggplant|aubergine/i, '🍆', 'produce'],
  [/egg/i, '🥚', 'dairy'],
  [/butter/i, '🧈', 'dairy'],
  [/milk|cream/i, '🥛', 'dairy'],
  // Produce
  [/grape leaves|vine leaves|leaves|herb|dill|parsley|mint|basil|oregano leaf/i, '🍃', 'produce'],
  [/tomato/i, '🍅', 'produce'],
  [/cucumber/i, '🥒', 'produce'],
  [/onion|shallot|scallion|leek/i, '🧅', 'produce'],
  [/garlic/i, '🧄', 'produce'],
  [/lemon/i, '🍋', 'produce'],
  [/lime/i, '🍋', 'produce'],
  [/orange/i, '🍊', 'produce'],
  [/apple/i, '🍎', 'produce'],
  [/grape/i, '🍇', 'produce'],
  [/olive oil/i, '🫒', 'pantry'],
  [/olive/i, '🫒', 'produce'],
  [/sweet potato/i, '🍠', 'produce'],
  [/potato/i, '🥔', 'produce'],
  [/carrot/i, '🥕', 'produce'],
  [/black pepper|salt|spice|cumin|paprika|cinnamon|oregano|seasoning/i, '🧂', 'pantry'],
  [/pepper|capsicum/i, '🫑', 'produce'],
  [/chili|chile|jalape/i, '🌶️', 'produce'],
  [/lettuce|spinach|cabbage|kale|greens|romaine/i, '🥬', 'produce'],
  [/broccoli/i, '🥦', 'produce'],
  [/mushroom/i, '🍄', 'produce'],
  [/corn/i, '🌽', 'produce'],
  [/avocado/i, '🥑', 'produce'],
  [/zucchini|courgette/i, '🥒', 'produce'],
  [/bean|chickpea|lentil/i, '🫘', 'pantry'],
  // Pantry
  [/pita|bread|bun|roll\b|baguette/i, '🫓', 'pantry'],
  [/rice/i, '🍚', 'pantry'],
  [/pasta|orzo|spaghetti|noodle/i, '🍝', 'pantry'],
  [/flour|phyllo|filo|dough/i, '🌾', 'pantry'],
  [/honey/i, '🍯', 'pantry'],
  [/sugar/i, '🍬', 'pantry'],
  [/nut|walnut|almond|pistachio/i, '🥜', 'pantry'],
  [/oil/i, '🫗', 'pantry'],
  [/vinegar|sauce|dressing/i, '🫙', 'pantry'],
  [/fries/i, '🍟', 'pantry'],
  [/soda|cola|sprite|juice/i, '🥤', 'pantry'],
  [/coffee/i, '☕', 'pantry'],
  [/water/i, '💧', 'pantry'],
]

// Whether the catalog has a picture for this name; false means the letter placeholder.
export function inCatalog(name: string): boolean {
  return FOODS.some(([match]) => match.test(name))
}

export function foodFor(name: string): Food {
  const found = FOODS.find(([match]) => match.test(name))
  if (found) return { picture: found[1], kind: found[2] }
  return { picture: name.trim().charAt(0).toUpperCase() || '?', kind: 'pantry' }
}
