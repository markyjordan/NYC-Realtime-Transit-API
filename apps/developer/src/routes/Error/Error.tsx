import * as stylex from '@stylexjs/stylex'
import { Link, useRouteError } from 'react-router'
import homeIcon from '../../assets/nyc-realtime-transit-home-icon.svg'
import { colors } from '../../styles/tokens.stylex'

const styles = stylex.create({
  errorPage: {
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'center',
    alignItems: 'center',
    minHeight: '100dvh',
    backgroundColor: colors.offWhite,
    paddingBlock: '2.5rem',
    paddingInline: '1.25rem',
  },
  errorContent: {
    width: '100%',
    maxWidth: 520,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
  },
  logoLink: {
    display: 'inline-flex',
    alignItems: 'center',
    marginBottom: '1.75rem',
  },
  logo: {
    height: 44,
    width: 44,
    display: 'block',
    borderRadius: 10,
  },
  card: {
    width: '100%',
    backgroundColor: colors.paper,
    borderRadius: 24,
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    boxShadow: '0 12px 40px rgba(11, 11, 11, 0.08)',
    paddingBlock: {
      default: '2.5rem',
      '@media (max-width: 480px)': '2rem',
    },
    paddingInline: {
      default: '2.25rem',
      '@media (max-width: 480px)': '1.35rem',
    },
    textAlign: 'center',
  },
  errorTitle: {
    fontSize: {
      default: '1.9rem',
      '@media (max-width: 480px)': '1.55rem',
    },
    color: colors.textDark,
    marginBottom: '0.75rem',
    fontWeight: 700,
  },
  errorMessage: {
    fontSize: '1.05rem',
    color: colors.textMedium,
    marginBottom: '2rem',
    lineHeight: 1.6,
  },
  actions: {
    display: 'flex',
    justifyContent: 'center',
    flexWrap: 'wrap',
    gap: '0.75rem',
  },
  homeButton: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.black,
    color: 'white',
    borderWidth: 0,
    borderStyle: 'none',
    paddingBlock: '0.75rem',
    paddingInline: '1.5rem',
    borderRadius: 999,
    fontSize: '0.98rem',
    fontWeight: 600,
    cursor: 'pointer',
    transform: 'scale(1)',
    transition:
      'transform 160ms cubic-bezier(0.23, 1, 0.32, 1), background-color 160ms ease',
    ':active': {
      transform: 'scale(0.97)',
    },
  },
  homeButtonHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: colors.black,
        ':hover': colors.subwayBlue,
      },
    },
  },
  getStartedButton: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.paper,
    color: colors.textDark,
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    paddingBlock: '0.75rem',
    paddingInline: '1.5rem',
    borderRadius: 999,
    fontSize: '0.98rem',
    fontWeight: 600,
    transform: 'scale(1)',
    transition:
      'transform 160ms cubic-bezier(0.23, 1, 0.32, 1), background-color 160ms ease, border-color 160ms ease',
    ':active': {
      transform: 'scale(0.97)',
    },
  },
  getStartedButtonHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: colors.paper,
        ':hover': colors.mist,
      },
      borderColor: {
        default: colors.border,
        ':hover': colors.subwayBlue,
      },
    },
  },
})

function getErrorMessage(error: unknown): string {
  if (error && typeof error === 'object') {
    if ('statusText' in error && typeof error.statusText === 'string' && error.statusText) {
      return error.statusText
    }
    if ('message' in error && typeof error.message === 'string' && error.message) {
      return error.message
    }
  }
  return 'An unexpected error occurred'
}

type ErrorPageProps = {
  notFound?: boolean
}

export default function ErrorPage({ notFound = false }: ErrorPageProps) {
  const error = useRouteError()
  const message = notFound
    ? 'The page you are looking for does not exist yet.'
    : getErrorMessage(error)

  return (
    <div {...stylex.props(styles.errorPage)}>
      <div {...stylex.props(styles.errorContent)}>
        <Link to="/" {...stylex.props(styles.logoLink)} aria-label="NYC Realtime Transit API home">
          <img src={homeIcon} alt="" {...stylex.props(styles.logo)} />
        </Link>
        <div {...stylex.props(styles.card)}>
          <h1 {...stylex.props(styles.errorTitle)}>
            {notFound ? 'Page not found' : 'Oops! Something went wrong'}
          </h1>
          <p {...stylex.props(styles.errorMessage)}>{message}</p>
          <div {...stylex.props(styles.actions)}>
            <Link to="/" {...stylex.props(styles.homeButton, styles.homeButtonHoverable)}>
              Go back to Home
            </Link>
            <Link
              to="/get-started"
              {...stylex.props(styles.getStartedButton, styles.getStartedButtonHoverable)}
            >
              Get Started
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
