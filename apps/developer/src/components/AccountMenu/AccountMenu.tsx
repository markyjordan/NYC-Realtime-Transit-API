import { useClerk, useUser } from '@clerk/react'
import * as stylex from '@stylexjs/stylex'
import { useEffect, useId, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router'
import { getAccountLabel } from '../../hooks/useAccountLabel'
import { normalizeName } from '../../hooks/useNormalizeUserName'
import { colors } from '../../styles/tokens.stylex'
import Icon from '../Icon/Icon'

type AccountMenuProps = {
  variant?: 'header' | 'mobile' | 'cta'
  onNavigate?: () => void
}

const styles = stylex.create({
  root: {
    position: 'relative',
    display: 'inline-flex',
    minWidth: 0,
  },
  rootHeader: {
    maxWidth: 240,
    height: '100%',
    alignItems: 'center',
  },
  rootMobile: {
    display: 'flex',
    width: '100%',
    marginTop: '0.5rem',
  },
  rootCta: {
    maxWidth: '100%',
  },
  trigger: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '0.35rem',
    minWidth: 0,
    maxWidth: '100%',
    borderWidth: 0,
    borderStyle: 'none',
    fontFamily: 'inherit',
    backgroundColor: colors.black,
    color: 'white',
    fontWeight: 600,
    textDecoration: 'none',
    cursor: 'pointer',
    transform: 'scale(1)',
    transition:
      'background-color 150ms ease, transform 140ms cubic-bezier(0.23, 1, 0.32, 1)',
    ':active': {
      transform: 'scale(0.97)',
    },
  },
  triggerHeader: {
    fontSize: '0.95rem',
    lineHeight: 1.4,
    paddingBlock: '0.5rem',
    paddingInline: '1.1rem',
    borderRadius: 999,
  },
  triggerMobile: {
    width: '100%',
    fontSize: '1rem',
    paddingBlock: '0.75rem',
    paddingInline: '1rem',
    borderRadius: 999,
    transition: 'transform 140ms cubic-bezier(0.23, 1, 0.32, 1)',
  },
  triggerCta: {
    fontSize: '1rem',
    lineHeight: 1.3,
    paddingBlock: '0.8rem',
    paddingInline: '1.75rem',
    borderRadius: 999,
  },
  triggerHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: colors.black,
        ':hover': colors.subwayBlue,
      },
    },
  },
  label: {
    minWidth: 0,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  chevron: {
    flexShrink: 0,
    fontSize: '1.1em',
    transition: 'transform 150ms ease',
  },
  chevronOpen: {
    transform: 'rotate(180deg)',
  },
  menu: {
    position: 'absolute',
    top: 'calc(100% + 0.5rem)',
    right: 0,
    zIndex: 120,
    minWidth: 180,
    padding: '0.35rem',
    display: 'flex',
    flexDirection: 'column',
    gap: '0.15rem',
    backgroundColor: colors.paper,
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    borderRadius: 12,
    boxShadow: '0 12px 28px rgba(11, 11, 11, 0.14)',
  },
  menuHeader: {
    top: 'calc(100% + 1px)',
  },
  menuWide: {
    left: 0,
    right: 0,
    minWidth: 0,
  },
  menuCta: {
    right: 'auto',
    left: '50%',
    transform: 'translateX(-50%)',
  },
  menuAccountDetails: {
    display: 'flex',
    flexDirection: 'column',
    gap: '0.1rem',
    paddingBlock: '0.5rem',
    paddingInline: '0.75rem',
    marginBottom: '0.15rem',
    borderBottomWidth: 1,
    borderBottomStyle: 'solid',
    borderBottomColor: colors.border,
  },
  menuAccountName: {
    color: colors.textDark,
    fontSize: '0.9rem',
    fontWeight: 600,
    lineHeight: 1.35,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  menuAccountEmail: {
    color: colors.textMedium,
    fontSize: '0.82rem',
    lineHeight: 1.35,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  menuItem: {
    display: 'flex',
    alignItems: 'center',
    width: '100%',
    paddingBlock: '0.6rem',
    paddingInline: '0.75rem',
    borderRadius: 8,
    borderWidth: 0,
    borderStyle: 'none',
    backgroundColor: 'transparent',
    color: colors.textDark,
    fontFamily: 'inherit',
    fontSize: '0.95rem',
    fontWeight: 500,
    lineHeight: 1.4,
    textAlign: 'left',
    textDecoration: 'none',
    cursor: 'pointer',
    transition: 'background-color 120ms ease',
  },
  menuItemHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: 'transparent',
        ':hover': colors.mist,
      },
    },
  },
  menuItemDisabled: {
    opacity: 0.6,
    cursor: 'default',
  },
})

export default function AccountMenu({ variant = 'header', onNavigate }: AccountMenuProps) {
  const { user } = useUser()
  const { signOut } = useClerk()
  const { pathname } = useLocation()
  const [trackedPathname, setTrackedPathname] = useState(pathname)
  const [open, setOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const menuId = useId()

  const rootStyle =
    variant === 'mobile' ? styles.rootMobile : variant === 'cta' ? styles.rootCta : styles.rootHeader
  const triggerStyle =
    variant === 'mobile'
      ? styles.triggerMobile
      : variant === 'cta'
        ? styles.triggerCta
        : styles.triggerHeader

  if (trackedPathname !== pathname) {
    setTrackedPathname(pathname)
    setOpen(false)
  }

  useEffect(() => {
    if (!open) {
      return
    }

    const handlePointerDown = (event: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false)
      }
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false)
        triggerRef.current?.focus()
      }
    }

    document.addEventListener('pointerdown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)

    return () => {
      document.removeEventListener('pointerdown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  if (!user) {
    return (
      <div {...stylex.props(styles.root, rootStyle)}>
        <Link
          to="/get-started"
          {...stylex.props(styles.trigger, triggerStyle, styles.triggerHoverable)}
        >
          <span {...stylex.props(styles.label)}>Get Started</span>
        </Link>
      </div>
    )
  }

  const accountLabel = getAccountLabel(user, 'Account')
  const accountName =
    [normalizeName(user.firstName), normalizeName(user.lastName)]
      .filter(Boolean)
      .join(' ')
      .trim() ||
    user.fullName?.trim() ||
    user.username?.trim() ||
    ''
  const accountEmail = user.primaryEmailAddress?.emailAddress ?? ''

  const handleSignOut = async () => {
    if (signingOut) {
      return
    }

    setSigningOut(true)

    try {
      await signOut({ redirectUrl: '/' })
    } catch {
      setSigningOut(false)
    }
  }

  return (
    <div ref={rootRef} {...stylex.props(styles.root, rootStyle)}>
      <button
        ref={triggerRef}
        type="button"
        title={accountLabel}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((isOpen) => !isOpen)}
        {...stylex.props(styles.trigger, triggerStyle, styles.triggerHoverable)}
      >
        <span {...stylex.props(styles.label)}>{accountLabel}</span>
        <Icon
          name="expand_more"
          style={[styles.chevron, open && styles.chevronOpen]}
        />
      </button>

      {open ? (
        <div
          id={menuId}
          role="menu"
          aria-label="Account menu"
          {...stylex.props(
            styles.menu,
            variant === 'header' && styles.menuHeader,
            variant === 'mobile' && styles.menuWide,
            variant === 'cta' && styles.menuCta,
          )}
        >
          {accountName || accountEmail ? (
            <div {...stylex.props(styles.menuAccountDetails)}>
              {accountName ? (
                <span {...stylex.props(styles.menuAccountName)}>{accountName}</span>
              ) : null}
              {accountEmail ? (
                <span {...stylex.props(styles.menuAccountEmail)}>{accountEmail}</span>
              ) : null}
            </div>
          ) : null}
          <Link
            role="menuitem"
            to="/dashboard"
            onClick={() => {
              setOpen(false)
              onNavigate?.()
            }}
            {...stylex.props(styles.menuItem, styles.menuItemHoverable)}
          >
            Dashboard
          </Link>
          <button
            role="menuitem"
            type="button"
            disabled={signingOut}
            onClick={() => {
              void handleSignOut()
            }}
            {...stylex.props(
              styles.menuItem,
              styles.menuItemHoverable,
              signingOut && styles.menuItemDisabled,
            )}
          >
            {signingOut ? 'Logging out…' : 'Log out'}
          </button>
        </div>
      ) : null}
    </div>
  )
}
