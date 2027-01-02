import * as stylex from '@stylexjs/stylex'
import { Outlet, ScrollRestoration, useLocation } from 'react-router'
import { useNormalizedUserName } from '../../hooks/useNormalizedUserName'
import { colors } from '../../styles/tokens.stylex'
import Footer from '../Footer/Footer'
import Header from '../Header/Header'

const styles = stylex.create({
  rootLayout: {
    minHeight: '100dvh',
    width: '100%',
    backgroundColor: colors.offWhite,
    display: 'flex',
    flexDirection: 'column',
  },
  mainContent: {
    flex: 1,
    width: '100%',
  },
})

export default function RootLayout() {
  useNormalizedUserName()
  const location = useLocation()
  const isGetStartedPage =
    location.pathname === '/get-started' ||
    location.pathname === '/auth' ||
    location.pathname === '/sso-callback'

  return (
    <div {...stylex.props(styles.rootLayout)}>
      <ScrollRestoration />
      {!isGetStartedPage && <Header />}
      <main {...stylex.props(styles.mainContent)}>
        <Outlet />
      </main>
      {!isGetStartedPage && <Footer />}
    </div>
  )
}
