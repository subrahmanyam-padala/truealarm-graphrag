import { Slot } from '@radix-ui/react-slot'
import { cva } from 'class-variance-authority'
import { clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'
import type { ComponentProps } from 'react'
// Local shadcn/ui button primitive
const variants = cva('btn', {
  variants: { variant: { primary: 'primary', outline: 'outline', ghost: 'ghost', icon: 'icon' } },
  defaultVariants: { variant: 'outline' },
})
export function Button({
  className,
  asChild,
  variant,
  ...props
}: ComponentProps<'button'> & {
  asChild?: boolean
  variant?: 'primary' | 'outline' | 'ghost' | 'icon'
}) {
  const Comp = asChild ? Slot : 'button'
  return <Comp className={twMerge(clsx(variants({ variant }), className))} {...props} />
}
