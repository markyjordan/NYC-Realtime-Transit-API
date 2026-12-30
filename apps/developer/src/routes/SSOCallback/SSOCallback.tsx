import { HandleSSOCallback } from '@clerk/react'
import * as stylex from '@stylexjs/stylex'
import { useNavigate } from 'react-router'
import { styles } from './SSOCallback.styles'

export default function SSOCallback() {
  const navigate = useNavigate()

  return (
    <div {...stylex.props(styles.page)}>
      <HandleSSOCallback
        navigateToApp={({ decorateUrl }) => {
          const destination = decorateUrl('/')
          if (destination.startsWith('http')) {
            window.location.href = destination
            return
          }
          navigate(destination)
        }}
        navigateToSignIn={() => navigate('/get-started')}
        navigateToSignUp={() => navigate('/get-started')}
      />
      <p {...stylex.props(styles.message)}>Completing sign in…</p>
    </div>
  )
}
