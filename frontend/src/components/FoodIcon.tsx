// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  Avocado,
  Bird,
  Bone,
  BowlFood,
  BowlSteam,
  Bread,
  Cake,
  Carrot,
  Cheese,
  Cherries,
  Coffee,
  Cookie,
  Cow,
  Cube,
  Drop,
  Egg,
  Fish,
  Flame,
  ForkKnife,
  Grains,
  Hamburger,
  Jar,
  JarLabel,
  Leaf,
  Nut,
  Orange,
  OrangeSlice,
  Pepper,
  PintGlass,
  Plant,
  Shrimp,
  Tree,
  type Icon,
} from '@phosphor-icons/react'
import type { FoodIconName } from '../lib/food'

const ICONS: Record<FoodIconName, Icon> = {
  Avocado,
  Bird,
  Bone,
  BowlFood,
  BowlSteam,
  Bread,
  Cake,
  Carrot,
  Cheese,
  Cherries,
  Coffee,
  Cookie,
  Cow,
  Cube,
  Drop,
  Egg,
  Fish,
  Flame,
  ForkKnife,
  Grains,
  Hamburger,
  Jar,
  JarLabel,
  Leaf,
  Nut,
  Orange,
  OrangeSlice,
  Pepper,
  PintGlass,
  Plant,
  Shrimp,
  Tree,
}

// A food or dish icon from the catalog (lib/food.ts, lib/dishPicture.ts), or the letter when there
// is none. Sized in em, so each tile's font-size sets how big it draws.
export function FoodIcon({ icon, letter }: { icon: FoodIconName | null; letter: string }) {
  if (!icon) return <>{letter}</>
  const Glyph = ICONS[icon]
  return <Glyph size="1.15em" weight="duotone" data-icon={icon} />
}
