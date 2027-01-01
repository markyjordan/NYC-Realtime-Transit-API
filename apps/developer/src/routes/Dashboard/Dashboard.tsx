import { useUser } from '@clerk/react'
import * as stylex from '@stylexjs/stylex'
import { Navigate } from 'react-router'
import { useAccountLabel } from '../../hooks/useAccountLabel'
import { colors } from '../../styles/tokens.stylex'

const styles = stylex.create({
  page: {
    width: '100%',
    paddingBlock: {
      default: '4rem',
      '@media (max-width: 768px)': '2.5rem',
    },
    paddingInline: {
      default: '1.5rem',
      '@media (max-width: 768px)': '1.25rem',
    },
  },
  container: {
    maxWidth: 1000,
    marginInline: 'auto',
  },
  card: {
    backgroundColor: colors.paper,
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    borderRadius: 20,
    paddingBlock: {
      default: '2.5rem',
      '@media (max-width: 768px)': '1.75rem',
    },
    paddingInline: {
      default: '2.5rem',
      '@media (max-width: 768px)': '1.5rem',
    },
    boxShadow: '0 2px 10px rgba(11, 11, 11, 0.05)',
  },
  title: {
    fontSize: {
      default: '2.25rem',
      '@media (max-width: 768px)': '1.75rem',
    },
    color: colors.textDark,
    fontWeight: 700,
    marginBottom: '0.75rem',
  },
  text: {
    color: colors.textMedium,
    fontSize: '1.05rem',
    lineHeight: 1.65,
    marginBottom: '0.5rem',
  },
})

export default function Dashboard() {
  const { isLoaded, isSignedIn } = useUser()
  const accountLabel = useAccountLabel('there')

  if (!isLoaded) {
    return (
      <div {...stylex.props(styles.page)}>
        <div {...stylex.props(styles.container)}>
          <p {...stylex.props(styles.text)}>Loading your dashboard…</p>
        </div>
      </div>
    )
  }

  if (!isSignedIn) {
    return <Navigate to="/get-started" replace />
  }

  return (
    <div {...stylex.props(styles.page)}>
      <div {...stylex.props(styles.container)}>
        <div {...stylex.props(styles.card)}>
          <h1 {...stylex.props(styles.title)}>Dashboard</h1>
          <p {...stylex.props(styles.text)}>Welcome back, {accountLabel}.</p>
          <p {...stylex.props(styles.text)}>Your API credentials and usage will appear here.</p>
        </div>
      </div>
    </div>
  )
}
