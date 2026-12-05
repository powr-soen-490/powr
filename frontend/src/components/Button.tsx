// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ButtonHTMLAttributes } from 'react'
import { motion } from 'motion/react'
import { Icon, type IconName } from './Icon'

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'md' | 'sm'
  icon?: IconName
}

// A soft press: buttons shrink a little when pressed and lift a hair on hover. Native drag and
// animation handlers are left out because Motion uses those names for its own events.
const PRESS = { whileTap: { scale: 0.96 }, whileHover: { y: -1 }, transition: { type: 'spring', stiffness: 500, damping: 30 } } as const

type MotionSafe<T> = Omit<T, 'onDrag' | 'onDragStart' | 'onDragEnd' | 'onAnimationStart'>

export function Button({ variant = 'secondary', size = 'md', icon, className, children, ...rest }: MotionSafe<ButtonProps>) {
  const classes = ['btn', `btn-${variant}`, size === 'sm' && 'btn-sm', className].filter(Boolean).join(' ')
  const pressable = !rest.disabled
  return (
    <motion.button type="button" className={classes} {...(pressable ? PRESS : {})} {...rest}>
      {icon && <Icon name={icon} />}
      {children}
    </motion.button>
  )
}

type IconButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> & {
  icon: IconName
  label: string
  variant?: 'ghost' | 'secondary'
  size?: 'md' | 'sm'
}

// Square button with only an icon; the label becomes its accessible name and tooltip.
export function IconButton({ icon, label, variant = 'ghost', size = 'md', className, ...rest }: MotionSafe<IconButtonProps>) {
  const classes = ['btn', 'btn-icon', `btn-${variant}`, size === 'sm' && 'btn-sm', className].filter(Boolean).join(' ')
  return (
    <motion.button type="button" className={classes} aria-label={label} title={label} whileTap={{ scale: 0.9 }} {...rest}>
      <Icon name={icon} size={20} />
    </motion.button>
  )
}
