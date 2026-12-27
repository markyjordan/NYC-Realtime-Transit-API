import type { StyleXStyles } from '@stylexjs/stylex'
import * as stylex from '@stylexjs/stylex'
import { fonts } from '../../styles/constants.stylex'
import { colors } from '../../styles/tokens.stylex'

const styles = stylex.create({
  badge: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 6,
    fontWeight: 600,
    letterSpacing: '0.04em',
    textTransform: 'uppercase',
    lineHeight: 1,
    userSelect: 'none',
    fontFamily: fonts.mono,
  },
  md: {
    fontSize: '0.75rem',
    paddingBlock: '0.25rem',
    paddingInline: '0.55rem',
  },
  sm: {
    fontSize: '0.64rem',
    paddingBlock: '0.2rem',
    paddingInline: '0.45rem',
  },
  get: {
    backgroundColor: colors.subwayGreen,
    color: '#FFFFFF',
  },
  post: {
    backgroundColor: colors.subwayOrange,
    color: '#FFFFFF',
  },
  put: {
    backgroundColor: colors.subwayBlue,
    color: '#FFFFFF',
  },
  patch: {
    backgroundColor: '#6B3FA0',
    color: '#FFFFFF',
  },
  delete: {
    backgroundColor: '#C62828',
    color: '#FFFFFF',
  },
  query: {
    backgroundColor: '#0E7490',
    color: '#FFFFFF',
  },
})

type MethodTone = 'get' | 'post' | 'put' | 'patch' | 'delete' | 'query'

function normalizeMethod(method: string): string {
  const normalized = method.trim().toUpperCase()
  return normalized === 'DEL' ? 'DELETE' : normalized
}

function getTone(method: string): MethodTone {
  switch (method) {
    case 'POST':
      return 'post'
    case 'PUT':
      return 'put'
    case 'PATCH':
      return 'patch'
    case 'DELETE':
      return 'delete'
    case 'QUERY':
      return 'query'
    case 'GET':
    default:
      return 'get'
  }
}

type MethodBadgeProps = {
  method: string
  size?: 'sm' | 'md'
  shortLabel?: boolean
  style?: StyleXStyles
}

export default function MethodBadge({
  method,
  size = 'md',
  shortLabel = false,
  style,
}: MethodBadgeProps) {
  const normalized = normalizeMethod(method)
  const label = shortLabel && normalized === 'DELETE' ? 'DEL' : normalized
  return (
    <span
      {...stylex.props(
        styles.badge,
        size === 'sm' ? styles.sm : styles.md,
        styles[getTone(normalized)],
        style,
      )}
    >
      {label}
    </span>
  )
}
