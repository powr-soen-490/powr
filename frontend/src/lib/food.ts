// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// An ingredient's icon from the catalog below, until a picture is uploaded (Vendors, or when it is
// created in Menu Mapping; see FoodPicture): a Phosphor icon drawn in the brand style (no
// emoji, which looks different on every system), and a kind that sets the tile colour.
// Unknown ingredients get their first letter on a neutral tile.

// Names of the Phosphor icons used for food; components/FoodIcon.tsx draws them.
export type FoodIconName =
  | 'Avocado'
  | 'Bird'
  | 'Bone'
  | 'BowlFood'
  | 'BowlSteam'
  | 'Bread'
  | 'Cake'
  | 'Carrot'
  | 'Cheese'
  | 'Cherries'
  | 'Coffee'
  | 'Cookie'
  | 'Cow'
  | 'Cube'
  | 'Drop'
  | 'Egg'
  | 'Fish'
  | 'Flame'
  | 'ForkKnife'
  | 'Grains'
  | 'Hamburger'
  | 'Jar'
  | 'JarLabel'
  | 'Leaf'
  | 'Nut'
  | 'Orange'
  | 'OrangeSlice'
  | 'Pepper'
  | 'PintGlass'
  | 'Plant'
  | 'Shrimp'
  | 'Tree'

export type FoodKind = 'meat' | 'dairy' | 'produce' | 'pantry'

// `icon` is null when nothing in the catalog matches; `letter` is shown then.
export type Food = { icon: FoodIconName | null; letter: string; kind: FoodKind }

// The icon catalog: the first match wins, so specific names come before general ones
// ("grape leaves" before "grape", "black pepper" before "pepper").
const FOODS: [match: RegExp, icon: FoodIconName, kind: FoodKind][] = [
  // Meat and fish
  [/chicken/i, 'Bird', 'meat'],
  [/lamb/i, 'Bone', 'meat'],
  [/beef|steak|veal/i, 'Cow', 'meat'],
  [/pork|bacon|ham\b|sausage|loukaniko/i, 'Bone', 'meat'],
  [/shrimp|prawn/i, 'Shrimp', 'meat'],
  [/octopus|calamari|squid/i, 'Fish', 'meat'],
  [/fish|salmon|cod|tuna|sea bass|branzino|bream/i, 'Fish', 'meat'],
  // Dairy and eggs
  [/feta|cheese|kasseri|halloumi|mozzarella|parmesan/i, 'Cheese', 'dairy'],
  [/yogurt|tzatziki/i, 'Jar', 'dairy'],
  // Before egg: eggplant contains "egg".
  [/eggplant|aubergine/i, 'Plant', 'produce'],
  [/egg/i, 'Egg', 'dairy'],
  [/butter/i, 'Cube', 'dairy'],
  [/milk|cream/i, 'Drop', 'dairy'],
  // Produce
  [/grape leaves|vine leaves|leaves|herb|dill|parsley|mint|basil|oregano leaf/i, 'Leaf', 'produce'],
  [/tomato/i, 'Cherries', 'produce'],
  [/cucumber/i, 'Plant', 'produce'],
  [/onion|shallot|scallion|leek/i, 'Plant', 'produce'],
  [/garlic/i, 'Plant', 'produce'],
  [/lemon|lime/i, 'OrangeSlice', 'produce'],
  [/orange/i, 'Orange', 'produce'],
  [/apple/i, 'Orange', 'produce'],
  [/grape/i, 'Cherries', 'produce'],
  [/olive oil/i, 'Drop', 'pantry'],
  [/olive/i, 'Cherries', 'produce'],
  [/potato/i, 'Plant', 'produce'],
  [/carrot/i, 'Carrot', 'produce'],
  [/black pepper|salt|spice|cumin|paprika|cinnamon|oregano|seasoning/i, 'JarLabel', 'pantry'],
  [/pepper|capsicum|chili|chile|jalape/i, 'Pepper', 'produce'],
  [/lettuce|spinach|cabbage|kale|greens|romaine/i, 'Leaf', 'produce'],
  [/broccoli/i, 'Tree', 'produce'],
  [/mushroom/i, 'Plant', 'produce'],
  [/corn/i, 'Grains', 'produce'],
  [/avocado/i, 'Avocado', 'produce'],
  [/zucchini|courgette/i, 'Plant', 'produce'],
  [/bean|chickpea|lentil/i, 'Grains', 'pantry'],
  // Pantry
  [/pita|bread|bun|roll\b|baguette/i, 'Bread', 'pantry'],
  [/rice/i, 'BowlFood', 'pantry'],
  [/pasta|orzo|spaghetti|noodle/i, 'BowlFood', 'pantry'],
  [/flour|phyllo|filo|dough/i, 'Grains', 'pantry'],
  [/honey/i, 'Jar', 'pantry'],
  [/sugar/i, 'Cube', 'pantry'],
  [/nut|walnut|almond|pistachio/i, 'Nut', 'pantry'],
  [/oil/i, 'Drop', 'pantry'],
  [/vinegar|sauce|dressing/i, 'JarLabel', 'pantry'],
  [/fries/i, 'BowlFood', 'pantry'],
  [/soda|cola|sprite|juice/i, 'PintGlass', 'pantry'],
  [/coffee/i, 'Coffee', 'pantry'],
  [/water/i, 'Drop', 'pantry'],
]

// The letter shown when there is no icon: the name's first letter.
export function firstLetter(name: string): string {
  return name.trim().charAt(0).toUpperCase() || '?'
}

// Whether the catalog has a picture for this name; false means the letter placeholder.
export function inCatalog(name: string): boolean {
  return FOODS.some(([match]) => match.test(name))
}

export function foodFor(name: string): Food {
  const found = FOODS.find(([match]) => match.test(name))
  if (found) return { icon: found[1], letter: firstLetter(name), kind: found[2] }
  return { icon: null, letter: firstLetter(name), kind: 'pantry' }
}
