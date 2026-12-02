// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// What a dish shows before someone uploads its photo: an emoji when the name makes the dish
// obvious (a gyro, a salad), otherwise its first letter. Same emoji style as lib/food.ts.
const DISHES: [match: RegExp, picture: string][] = [
  // Before pitas: spanakopita and tiropita are pies that happen to end in "pita".
  [/pie|spanakopita|tiropita/i, '🥧'],
  [/gyro|pita|wrap/i, '🥙'],
  [/souvlaki|skewer|kebab|stick/i, '🍢'],
  [/salad/i, '🥗'],
  [/fries|potato/i, '🍟'],
  [/soda|drink|coke|sprite|juice|lemonade/i, '🥤'],
  [/coffee|espresso|frapp/i, '☕'],
  [/baklava|cake|dessert|galaktoboureko|loukoum/i, '🍰'],
  [/sandwich|club/i, '🥪'],
  [/burger/i, '🍔'],
  [/soup|avgolemono/i, '🍲'],
  [/fish|salmon|shrimp|calamari|octopus/i, '🐟'],
  [/chicken/i, '🍗'],
  [/dolma/i, '🍃'],
  [/rice/i, '🍚'],
  [/platter|plate|combo|meal|tray/i, '🍽️'],
]

export function dishPlaceholder(name: string): string {
  const found = DISHES.find(([match]) => match.test(name))
  if (found) return found[1]
  return name.trim().charAt(0).toUpperCase() || '?'
}
