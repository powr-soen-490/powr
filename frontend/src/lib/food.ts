// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// An ingredient's placeholder until a picture is uploaded on the Vendors page (FoodPicture): an emoji,
// which Windows draws as Fluent Emoji (the style picked in docs/design/brand), and a kind that
// sets the tile colour. Unknown ingredients get their first letter on a neutral tile.

export type FoodKind = 'meat' | 'dairy' | 'produce' | 'pantry'

export type Food = { picture: string; kind: FoodKind }

const FOODS: [match: RegExp, picture: string, kind: FoodKind][] = [
  [/chicken/i, '🍗', 'meat'],
  [/lamb/i, '🍖', 'meat'],
  [/beef/i, '🥩', 'meat'],
  [/feta|cheese/i, '🧀', 'dairy'],
  [/yogurt|tzatziki/i, '🥣', 'dairy'],
  [/egg/i, '🥚', 'dairy'],
  [/tomato/i, '🍅', 'produce'],
  [/cucumber/i, '🥒', 'produce'],
  [/onion/i, '🧅', 'produce'],
  [/lemon/i, '🍋', 'produce'],
  [/grape leaves|leaves|herb/i, '🍃', 'produce'],
  [/pita|bread/i, '🫓', 'pantry'],
  [/rice/i, '🍚', 'pantry'],
]

export function foodFor(name: string): Food {
  const found = FOODS.find(([match]) => match.test(name))
  if (found) return { picture: found[1], kind: found[2] }
  return { picture: name.trim().charAt(0).toUpperCase() || '?', kind: 'pantry' }
}
