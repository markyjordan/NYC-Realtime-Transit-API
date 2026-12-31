import * as stylex from '@stylexjs/stylex'
import { useState } from 'react'
import { Link, useLocation } from 'react-router'
import homeIcon from '../../assets/nyc-realtime-transit-home-icon.svg'
import { useAccountLabel } from '../../hooks/useAccountLabel'
import { colors } from '../../styles/tokens.stylex'
import Icon from '../Icon/Icon'

const styles = stylex.create({
  header: {
    position: 'sticky',
    top: 0,
    zIndex: 100,
    backgroundColor: colors.paper,
    borderBottomWidth: 1,
    borderBottomStyle: 'solid',
    borderBottomColor: colors.border,
    height: 72,
    width: '100%',
  },
  nav: {
    width: '100%',
    height: '100%',
    paddingInline: {
      default: '1.5rem',
      '@media (max-width: 968px)': '1.25rem',
    },
    display: 'grid',
    gridTemplateColumns: {
      default: '1fr auto 1fr',
      '@media (max-width: 860px)': '1fr auto',
    },
    alignItems: 'center',
    gap: '1rem',
  },
  navLeft: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'flex-start',
    minWidth: 0,
  },
  navCenter: {
    display: {
      default: 'flex',
      '@media (max-width: 860px)': 'none',
    },
    alignItems: 'center',
    gap: '0.25rem',
  },
  navRight: {
    display: {
      default: 'flex',
      '@media (max-width: 860px)': 'none',
    },
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: '0.5rem',
  },
  logoLink: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    height: 44,
    width: 44,
    borderRadius: 10,
  },
  logo: {
    height: 40,
    width: 40,
    display: 'block',
    borderRadius: 8,
  },
  navLink: {
    color: colors.textDark,
    textDecoration: 'none',
    fontWeight: 500,
    fontSize: '0.95rem',
    paddingBlock: '0.5rem',
    paddingInline: '0.85rem',
    borderRadius: 8,
    transition: 'background-color 150ms ease, color 150ms ease',
    lineHeight: 1.4,
    backgroundColor: 'transparent',
  },
  navLinkHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: 'transparent',
        ':hover': colors.mist,
      },
    },
  },
  navLinkActive: {
    color: colors.subwayBlue,
    fontWeight: 600,
    backgroundColor: colors.subwayBlueSoft,
  },
  navLinkActiveHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: colors.subwayBlueSoft,
        ':hover': colors.subwayBlueSoft,
      },
    },
  },
  getStarted: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    maxWidth: 240,
    minWidth: 0,
    backgroundColor: colors.black,
    color: 'white',
    fontWeight: 600,
    fontSize: '0.95rem',
    lineHeight: 1.4,
    paddingBlock: '0.5rem',
    paddingInline: '1.1rem',
    borderRadius: 999,
    transition: 'background-color 150ms ease, transform 140ms cubic-bezier(0.23, 1, 0.32, 1)',
    transform: 'scale(1)',
    ':active': {
      transform: 'scale(0.97)',
    },
  },
  getStartedLabel: {
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  getStartedHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: colors.black,
        ':hover': colors.subwayBlue,
      },
    },
  },
  menuButton: {
    display: {
      default: 'none',
      '@media (max-width: 860px)': 'inline-flex',
    },
    alignItems: 'center',
    justifyContent: 'center',
    width: 40,
    height: 40,
    borderRadius: 10,
    backgroundColor: 'transparent',
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    color: colors.textDark,
    cursor: 'pointer',
    transition: 'background-color 150ms ease, transform 140ms cubic-bezier(0.23, 1, 0.32, 1)',
  },
  menuButtonHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: 'transparent',
        ':hover': colors.mist,
      },
    },
  },
  menuButtonActive: {
    backgroundColor: colors.subwayBlueSoft,
  },
  menuIcon: {
    fontSize: 22,
  },
  mobilePanel: {
    display: {
      default: 'none',
      '@media (max-width: 860px)': 'flex',
    },
    position: 'absolute',
    top: '100%',
    left: 0,
    right: 0,
    flexDirection: 'column',
    gap: '0.25rem',
    paddingBlock: '0.75rem',
    paddingInline: '1rem',
    backgroundColor: colors.paper,
    borderBottomWidth: 1,
    borderBottomStyle: 'solid',
    borderBottomColor: colors.border,
    boxShadow: '0 12px 28px rgba(11, 11, 11, 0.1)',
  },
  mobileLink: {
    display: 'flex',
    alignItems: 'center',
    width: '100%',
    color: colors.textDark,
    textDecoration: 'none',
    fontWeight: 500,
    fontSize: '1rem',
    paddingBlock: '0.75rem',
    paddingInline: '0.85rem',
    borderRadius: 10,
    backgroundColor: 'transparent',
  },
  mobileLinkActive: {
    color: colors.subwayBlue,
    fontWeight: 600,
    backgroundColor: colors.subwayBlueSoft,
  },
  mobileGetStarted: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: '0.5rem',
    backgroundColor: colors.black,
    color: 'white',
    fontWeight: 600,
    fontSize: '1rem',
    paddingBlock: '0.75rem',
    paddingInline: '1rem',
    borderRadius: 999,
    transform: 'scale(1)',
    transition: 'transform 140ms cubic-bezier(0.23, 1, 0.32, 1)',
    ':active': {
      transform: 'scale(0.97)',
    },
  },
})

export default function Header() {
  const location = useLocation()
  const accountLabel = useAccountLabel()
  const [menuOpen, setMenuOpen] = useState(false)

  const isActive = (path: string) => location.pathname === path
  const closeMenu = () => setMenuOpen(false)

  return (
    <header {...stylex.props(styles.header)}>
      <nav {...stylex.props(styles.nav)} aria-label="Primary">
        <div {...stylex.props(styles.navLeft)}>
          <Link
            to="/"
            aria-label="NYC Realtime Transit API home"
            {...stylex.props(styles.logoLink)}
            onClick={closeMenu}
          >
            <img src={homeIcon} alt="" {...stylex.props(styles.logo)} />
          </Link>
        </div>

        <div {...stylex.props(styles.navCenter)}>
          <Link
            to="/documentation"
            aria-current={isActive('/documentation') ? 'page' : undefined}
            {...stylex.props(
              styles.navLink,
              styles.navLinkHoverable,
              isActive('/documentation') && styles.navLinkActive,
              isActive('/documentation') && styles.navLinkActiveHoverable,
            )}
          >
            Documentation
          </Link>
          <Link
            to="/about"
            aria-current={isActive('/about') ? 'page' : undefined}
            {...stylex.props(
              styles.navLink,
              styles.navLinkHoverable,
              isActive('/about') && styles.navLinkActive,
              isActive('/about') && styles.navLinkActiveHoverable,
            )}
          >
            About
          </Link>
        </div>

        <div {...stylex.props(styles.navRight)}>
          <Link
            to="/get-started"
            title={accountLabel}
            {...stylex.props(
              styles.getStarted,
              styles.getStartedHoverable,
              isActive('/get-started') && styles.navLinkActive,
            )}
          >
            <span {...stylex.props(styles.getStartedLabel)}>{accountLabel}</span>
          </Link>
        </div>

        <button
          type="button"
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={menuOpen}
          aria-controls="mobile-navigation"
          onClick={() => setMenuOpen((open) => !open)}
          {...stylex.props(
            styles.menuButton,
            styles.menuButtonHoverable,
            menuOpen && styles.menuButtonActive,
          )}
        >
          <Icon name={menuOpen ? 'close' : 'menu'} style={styles.menuIcon} />
        </button>
      </nav>

      {menuOpen ? (
        <div id="mobile-navigation" {...stylex.props(styles.mobilePanel)}>
          <Link
            to="/documentation"
            onClick={closeMenu}
            aria-current={isActive('/documentation') ? 'page' : undefined}
            {...stylex.props(
              styles.mobileLink,
              isActive('/documentation') && styles.mobileLinkActive,
            )}
          >
            Documentation
          </Link>
          <Link
            to="/about"
            onClick={closeMenu}
            aria-current={isActive('/about') ? 'page' : undefined}
            {...stylex.props(styles.mobileLink, isActive('/about') && styles.mobileLinkActive)}
          >
            About
          </Link>
          <Link
            to="/get-started"
            title={accountLabel}
            onClick={closeMenu}
            {...stylex.props(styles.mobileGetStarted)}
          >
            <span {...stylex.props(styles.getStartedLabel)}>{accountLabel}</span>
          </Link>
        </div>
      ) : null}
    </header>
  )
}
