import * as stylex from '@stylexjs/stylex'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import homeIcon from '../../assets/nyc-realtime-transit-home-icon.svg'
import Icon from '../../components/Icon/Icon'
import { styles } from './GetStarted.styles'

type AuthMode = 'sign-up' | 'sign-in'

type AuthFormData = {
  firstName: string
  lastName: string
  email: string
  password: string
}

const EMPTY_FORM: AuthFormData = {
  firstName: '',
  lastName: '',
  email: '',
  password: '',
}

function InfoCard() {
  return (
    <div {...stylex.props(styles.infoColumnContainer)}>
      <div {...stylex.props(styles.columnContent, styles.columnContentFullHeight)}>
        <div {...stylex.props(styles.infoCard)}>
          <div {...stylex.props(styles.infoCardStripe)} aria-hidden="true" />
          <h3 {...stylex.props(styles.infoCardTitle)}>What you&apos;ll get:</h3>
          <ul {...stylex.props(styles.infoCardList)}>
            <li {...stylex.props(styles.infoCardItem)}>
              <span {...stylex.props(styles.infoCardCheck)} aria-hidden="true">
                ✓
              </span>
              Access to NYC Realtime Transit API documentation
            </li>
            <li {...stylex.props(styles.infoCardItem)}>
              <span {...stylex.props(styles.infoCardCheck)} aria-hidden="true">
                ✓
              </span>
              Real-time subway and bus arrival data
            </li>
            <li {...stylex.props(styles.infoCardItem)}>
              <span {...stylex.props(styles.infoCardCheck)} aria-hidden="true">
                ✓
              </span>
              API credentials for your projects
            </li>
            <li {...stylex.props(styles.infoCardItem)}>
              <span {...stylex.props(styles.infoCardCheck)} aria-hidden="true">
                ✓
              </span>
              Rate limits suitable for development
            </li>
          </ul>
          <p {...stylex.props(styles.setupNote)}>
            Check the{' '}
            <a
              href="https://github.com/markyjordan/NYC-Realtime-Transit-API"
              target="_blank"
              rel="noopener noreferrer"
              {...stylex.props(styles.setupNoteLink)}
            >
              GitHub repo README
            </a>{' '}
            for setup instructions and other configurations.
          </p>

          <div {...stylex.props(styles.devMessage)}>
            <h3 {...stylex.props(styles.devMessageTitle)}>Developer preview</h3>
            <p {...stylex.props(styles.devMessageText)}>
              Authentication is not connected to a backend yet. Use the email form to preview the
              account flow.
            </p>
            <ol {...stylex.props(styles.devMessageList)}>
              <li {...stylex.props(styles.devMessageListItem)}>
                Create an account or sign in with email below.
              </li>
              <li {...stylex.props(styles.devMessageListItem)}>
                OAuth providers stay disabled until configured.
              </li>
              <li {...stylex.props(styles.devMessageListItem)}>
                Connect your backend when you are ready to issue live{' '}
                <code {...stylex.props(styles.devMessageCode)}>API keys</code>.
              </li>
            </ol>
          </div>
        </div>
      </div>
    </div>
  )
}

export default function GetStarted() {
  const navigate = useNavigate()
  const [mode, setMode] = useState<AuthMode>('sign-up')
  const [showEmailForm, setShowEmailForm] = useState(false)
  const [formData, setFormData] = useState<AuthFormData>(EMPTY_FORM)
  const [error, setError] = useState('')

  const handleToggleMode = () => {
    setMode((prevMode) => (prevMode === 'sign-up' ? 'sign-in' : 'sign-up'))
    setShowEmailForm(false)
    setError('')
  }

  const handleShowEmailForm = (show: boolean) => {
    setShowEmailForm(show)
    if (show) {
      setError('')
    }
  }

  const handleBack = () => {
    setShowEmailForm(false)
    setError('')
  }

  const handleFieldChange = (field: keyof AuthFormData, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }))
    setError('')
  }

  const handleOAuth = () => {
    // OAuth is disabled until authentication is configured.
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    navigate('/')
  }

  return (
    <div {...stylex.props(styles.getStartedPage)}>
      <Link to="/" {...stylex.props(styles.homeLogo)} aria-label="NYC Realtime Transit API home">
        <img src={homeIcon} alt="" {...stylex.props(styles.homeLogoImg)} />
      </Link>
      <div {...stylex.props(styles.gridContainer)}>
        <div {...stylex.props(styles.columnContainer)}>
          <div {...stylex.props(styles.columnContent)}>
            <div {...stylex.props(styles.header)}>
              <h1 {...stylex.props(styles.headerTitle)}>
                {mode === 'sign-up'
                  ? 'Create your NYC Realtime Transit\u00A0API account'
                  : 'Sign in to your NYC Realtime Transit\u00A0API account'}
              </h1>
            </div>

            <div {...stylex.props(styles.accountToggle)}>
              <span {...stylex.props(styles.accountText)}>
                {mode === 'sign-up' ? 'Already have an account?' : 'New to NYC Realtime Transit API?'}
              </span>
              <button
                type="button"
                {...stylex.props(styles.accountToggleButton)}
                onClick={handleToggleMode}
              >
                {mode === 'sign-up' ? 'Sign in' : 'Create account'}
              </button>
            </div>

            <div {...stylex.props(styles.authContainer)}>
              <div {...stylex.props(styles.devPlaceholder)}>
                {!showEmailForm ? (
                  <>
                    {error ? (
                      <div {...stylex.props(styles.error)} role="alert">
                        {error}
                      </div>
                    ) : null}
                    <div {...stylex.props(styles.oauthButtons)}>
                      <button
                        type="button"
                        {...stylex.props(styles.oauthButton, styles.oauthButtonDisabled)}
                        onClick={handleOAuth}
                        disabled
                      >
                        <span {...stylex.props(styles.oauthLogoContainer)}>
                          <img
                            src="/oauth/google.svg"
                            alt=""
                            {...stylex.props(styles.oauthLogo)}
                          />
                        </span>
                        Continue with Google
                      </button>
                      <button
                        type="button"
                        {...stylex.props(styles.oauthButton, styles.oauthButtonDisabled)}
                        onClick={handleOAuth}
                        disabled
                      >
                        <span {...stylex.props(styles.oauthLogoContainer)}>
                          <img
                            src="/oauth/github.svg"
                            alt=""
                            {...stylex.props(styles.oauthLogo)}
                          />
                        </span>
                        Continue with GitHub
                      </button>
                      <button
                        type="button"
                        {...stylex.props(styles.oauthButton, styles.oauthButtonDisabled)}
                        onClick={handleOAuth}
                        disabled
                      >
                        <span {...stylex.props(styles.oauthLogoContainer)}>
                          <img src="/oauth/x.svg" alt="" {...stylex.props(styles.oauthLogo)} />
                        </span>
                        Continue with X
                      </button>
                      <p {...stylex.props(styles.oauthHint)}>
                        Social sign-in is disabled in local dev. Use email below to continue.
                      </p>
                    </div>
                    <div {...stylex.props(styles.divider)}>
                      <span {...stylex.props(styles.dividerLine)} aria-hidden="true" />
                      <span {...stylex.props(styles.dividerText)}>OR</span>
                      <span {...stylex.props(styles.dividerLine)} aria-hidden="true" />
                    </div>
                    <button
                      type="button"
                      {...stylex.props(styles.emailButton)}
                      onClick={() => handleShowEmailForm(true)}
                    >
                      {mode === 'sign-up' ? 'Create account with email' : 'Sign in with email'}
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      type="button"
                      {...stylex.props(styles.backButton)}
                      onClick={handleBack}
                    >
                      ← Back
                    </button>

                    {error ? (
                      <div {...stylex.props(styles.error)} role="alert">
                        {error}
                      </div>
                    ) : null}

                    <form {...stylex.props(styles.emailForm)} onSubmit={handleSubmit}>
                      {mode === 'sign-up' ? (
                        <>
                          <div
                            {...stylex.props(styles.inputWrapper, stylex.defaultMarker())}
                          >
                            <Icon name="person" style={styles.inputIcon} />
                            <input
                              type="text"
                              name="firstName"
                              placeholder="First Name"
                              aria-label="First Name"
                              autoComplete="given-name"
                              {...stylex.props(styles.formInput)}
                              value={formData.firstName}
                              onChange={(event) =>
                                handleFieldChange('firstName', event.target.value)
                              }
                              required
                            />
                          </div>
                          <div
                            {...stylex.props(styles.inputWrapper, stylex.defaultMarker())}
                          >
                            <Icon name="person_outline" style={styles.inputIcon} />
                            <input
                              type="text"
                              name="lastName"
                              placeholder="Last Name (Optional)"
                              aria-label="Last Name (Optional)"
                              autoComplete="family-name"
                              {...stylex.props(styles.formInput)}
                              value={formData.lastName}
                              onChange={(event) =>
                                handleFieldChange('lastName', event.target.value)
                              }
                            />
                          </div>
                        </>
                      ) : null}
                      <div {...stylex.props(styles.inputWrapper, stylex.defaultMarker())}>
                        <Icon name="mail" style={styles.inputIcon} />
                        <input
                          type="email"
                          name="email"
                          placeholder="Enter your Email"
                          aria-label="Email address"
                          autoComplete="email"
                          inputMode="email"
                          {...stylex.props(styles.formInput)}
                          value={formData.email}
                          onChange={(event) => handleFieldChange('email', event.target.value)}
                          required
                        />
                      </div>
                      <div {...stylex.props(styles.inputWrapper, stylex.defaultMarker())}>
                        <Icon name="lock" style={styles.inputIcon} />
                        <input
                          type="password"
                          name="password"
                          placeholder="Enter your Password"
                          aria-label="Password"
                          autoComplete={
                            mode === 'sign-up' ? 'new-password' : 'current-password'
                          }
                          {...stylex.props(styles.formInput)}
                          value={formData.password}
                          onChange={(event) =>
                            handleFieldChange('password', event.target.value)
                          }
                          required
                        />
                      </div>
                      <button type="submit" {...stylex.props(styles.emailButton)}>
                        {mode === 'sign-up' ? 'Create account' : 'Sign in'}
                      </button>
                    </form>
                  </>
                )}

                <p {...stylex.props(styles.terms)}>
                  By continuing, you agree to use NYC Realtime Transit API for learning and practice
                  projects.
                </p>
              </div>
            </div>
          </div>
        </div>

        <InfoCard />
      </div>
    </div>
  )
}
