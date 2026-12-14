// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { firstLetter, type FoodIconName } from './food'

// What a dish shows before someone uploads its photo: an icon when the name makes the dish
// obvious (a gyro, a salad), otherwise its first letter. Same icon style as lib/food.ts.
const DISHES: [match: RegExp, icon: FoodIconName][] = [
  // Before pitas: spanakopita and tiropita are pies that happen to end in "pita".
  [/pie|spanakopita|tiropita/i, 'Cookie'],
  [/gyro|pita|wrap/i, 'Hamburger'],
  [/souvlaki|skewer|kebab|stick/i, 'Flame'],
  [/salad/i, 'Leaf'],
  [/fries|potato/i, 'BowlFood'],
  [/soda|drink|coke|sprite|juice|lemonade/i, 'PintGlass'],
  [/coffee|espresso|frapp/i, 'Coffee'],
  [/baklava|cake|dessert|galaktoboureko|loukoum/i, 'Cake'],
  [/sandwich|club/i, 'Hamburger'],
  [/burger/i, 'Hamburger'],
  [/soup|avgolemono/i, 'BowlSteam'],
  [/fish|salmon|shrimp|calamari|octopus/i, 'Fish'],
  [/chicken/i, 'Bird'],
  [/dolma/i, 'Leaf'],
  [/rice/i, 'BowlFood'],
  [/platter|plate|combo|meal|tray/i, 'ForkKnife'],
]

export function dishPlaceholder(name: string): { icon: FoodIconName | null; letter: string } {
  const found = DISHES.find(([match]) => match.test(name))
  return { icon: found ? found[1] : null, letter: firstLetter(name) }
}
