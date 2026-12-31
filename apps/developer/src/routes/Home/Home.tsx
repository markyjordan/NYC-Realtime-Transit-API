import * as stylex from '@stylexjs/stylex'
import { Link } from 'react-router'
import Hero from '../../components/Hero/Hero'
import { useAccountLabel } from '../../hooks/useAccountLabel'
import { colors } from '../../styles/tokens.stylex'

const styles = stylex.create({
  homePage: {
    width: '100%',
    margin: 0,
    padding: 0,
  },
  mainContent: {
    width: '100%',
  },
  container: {
    maxWidth: 1200,
    marginInline: 'auto',
    paddingInline: {
      default: '1.5rem',
      '@media (max-width: 768px)': '1.25rem',
    },
    width: '100%',
    position: 'relative',
    zIndex: 1,
  },
  sectionTitle: {
    fontSize: {
      default: '2.5rem',
      '@media (max-width: 768px)': '2rem',
    },
    textAlign: 'center',
    marginBottom: {
      default: '3rem',
      '@media (max-width: 768px)': '2.5rem',
    },
    color: colors.textDark,
    fontWeight: 700,
    position: 'relative',
  },
  sectionTitleUnderline: {
    position: 'absolute',
    bottom: '-0.5rem',
    left: '50%',
    transform: 'translateX(-50%)',
    width: {
      default: 80,
      '@media (max-width: 768px)': 60,
    },
    height: {
      default: 4,
      '@media (max-width: 768px)': 3,
    },
    backgroundImage: `linear-gradient(90deg, ${colors.subwayBlue}, ${colors.subwayYellow}, ${colors.subwayOrange})`,
    borderRadius: 2,
  },
  features: {
    backgroundColor: colors.paper,
    paddingBlock: {
      default: '5rem',
      '@media (max-width: 768px)': '3.25rem',
    },
    width: '100%',
    position: 'relative',
    scrollMarginTop: 72,
  },
  featuresGrid: {
    display: 'grid',
    gridTemplateColumns: {
      default: 'repeat(auto-fit, minmax(260px, 1fr))',
      '@media (max-width: 768px)': '1fr',
    },
    gap: {
      default: '1.5rem',
      '@media (max-width: 768px)': '1.25rem',
    },
  },
  feature: {
    backgroundColor: colors.offWhite,
    padding: {
      default: '2.25rem 2rem',
      '@media (max-width: 768px)': '1.75rem 1.5rem',
    },
    borderRadius: 18,
    boxShadow: '0 2px 10px rgba(11, 11, 11, 0.05)',
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    textAlign: 'center',
    position: 'relative',
    overflow: 'hidden',
  },
  featureBar: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    height: 4,
    backgroundImage: `linear-gradient(90deg, ${colors.subwayBlue}, ${colors.subwayYellow}, ${colors.subwayOrange})`,
  },
  featureTitle: {
    fontSize: '1.35rem',
    marginBottom: '0.85rem',
    color: colors.textDark,
    fontWeight: 700,
  },
  featureText: {
    color: colors.textMedium,
    lineHeight: 1.65,
    fontSize: '1rem',
  },
  gettingStarted: {
    backgroundColor: colors.mist,
    paddingBlock: {
      default: '5rem',
      '@media (max-width: 768px)': '3.25rem',
    },
    width: '100%',
    position: 'relative',
  },
  startGrid: {
    display: 'grid',
    gridTemplateColumns: {
      default: 'repeat(auto-fit, minmax(240px, 1fr))',
      '@media (max-width: 768px)': '1fr',
    },
    gap: {
      default: '1.5rem',
      '@media (max-width: 768px)': '1.25rem',
    },
  },
  startCard: {
    backgroundColor: colors.paper,
    padding: {
      default: '2.25rem 2rem',
      '@media (max-width: 768px)': '1.75rem 1.5rem',
    },
    borderRadius: 18,
    boxShadow: '0 4px 18px rgba(11, 11, 11, 0.06)',
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: colors.border,
    textAlign: 'center',
    position: 'relative',
    overflow: 'hidden',
  },
  startCardBar: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    height: 4,
    backgroundImage: `linear-gradient(90deg, ${colors.subwayBlue}, ${colors.subwayYellow}, ${colors.subwayOrange})`,
  },
  startCardTitle: {
    fontSize: '1.35rem',
    marginBottom: '0.85rem',
    color: colors.textDark,
    fontWeight: 700,
  },
  startCardText: {
    color: colors.textMedium,
    lineHeight: 1.65,
    fontSize: '1rem',
  },
  ctaRow: {
    display: 'flex',
    justifyContent: 'center',
    marginTop: '2.5rem',
  },
  ctaButton: {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    maxWidth: '100%',
    minWidth: 0,
    backgroundColor: colors.black,
    color: 'white',
    fontWeight: 600,
    fontSize: '1rem',
    lineHeight: 1.3,
    paddingBlock: '0.8rem',
    paddingInline: '1.75rem',
    borderRadius: 999,
    transform: 'scale(1)',
    transition:
      'background-color 150ms ease, transform 140ms cubic-bezier(0.23, 1, 0.32, 1)',
    ':active': {
      transform: 'scale(0.97)',
    },
  },
  ctaLabel: {
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  ctaButtonHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: colors.black,
        ':hover': colors.subwayBlue,
      },
    },
  },
})

export default function Home() {
  const accountLabel = useAccountLabel()

  return (
    <div {...stylex.props(styles.homePage)}>
      <Hero />
      <div {...stylex.props(styles.mainContent)}>
        <section id="features-section" {...stylex.props(styles.features)}>
          <div {...stylex.props(styles.container)}>
            <h2 {...stylex.props(styles.sectionTitle)}>
              Developer-First Transit API
              <span {...stylex.props(styles.sectionTitleUnderline)} aria-hidden="true" />
            </h2>
            <div {...stylex.props(styles.featuresGrid)}>
              <div {...stylex.props(styles.feature)}>
                <div {...stylex.props(styles.featureBar)} aria-hidden="true" />
                <h3 {...stylex.props(styles.featureTitle)}>Real-Time Arrivals</h3>
                <p {...stylex.props(styles.featureText)}>
                  Query live subway and bus arrival predictions for stations across New York City.
                </p>
              </div>
              <div {...stylex.props(styles.feature)}>
                <div {...stylex.props(styles.featureBar)} aria-hidden="true" />
                <h3 {...stylex.props(styles.featureTitle)}>Subway, Bus &amp; Rail</h3>
                <p {...stylex.props(styles.featureText)}>
                  One consistent REST surface for trains, buses, routes, stops, and station data.
                </p>
              </div>
              <div {...stylex.props(styles.feature)}>
                <div {...stylex.props(styles.featureBar)} aria-hidden="true" />
                <h3 {...stylex.props(styles.featureTitle)}>Clean REST Endpoints</h3>
                <p {...stylex.props(styles.featureText)}>
                  Predictable JSON responses, clear status codes, and copy-ready request examples.
                </p>
              </div>
            </div>
          </div>
        </section>

        <section {...stylex.props(styles.gettingStarted)}>
          <div {...stylex.props(styles.container)}>
            <h2 {...stylex.props(styles.sectionTitle)}>
              Get Started
              <span {...stylex.props(styles.sectionTitleUnderline)} aria-hidden="true" />
            </h2>
            <div {...stylex.props(styles.startGrid)}>
              <div {...stylex.props(styles.startCard)}>
                <div {...stylex.props(styles.startCardBar)} aria-hidden="true" />
                <h3 {...stylex.props(styles.startCardTitle)}>1. Create an account</h3>
                <p {...stylex.props(styles.startCardText)}>
                  Open the Get Started page to create your developer account and API credentials.
                </p>
              </div>
              <div {...stylex.props(styles.startCard)}>
                <div {...stylex.props(styles.startCardBar)} aria-hidden="true" />
                <h3 {...stylex.props(styles.startCardTitle)}>2. Explore the API</h3>
                <p {...stylex.props(styles.startCardText)}>
                  Browse endpoints covering arrivals, routes, stops, and service updates.
                </p>
              </div>
              <div {...stylex.props(styles.startCard)}>
                <div {...stylex.props(styles.startCardBar)} aria-hidden="true" />
                <h3 {...stylex.props(styles.startCardTitle)}>3. Build your app</h3>
                <p {...stylex.props(styles.startCardText)}>
                  Query the NYC Realtime Transit API from your web, mobile, or server application.
                </p>
              </div>
            </div>
            <div {...stylex.props(styles.ctaRow)}>
              <Link
                to="/get-started"
                title={accountLabel}
                {...stylex.props(styles.ctaButton, styles.ctaButtonHoverable)}
              >
                <span {...stylex.props(styles.ctaLabel)}>{accountLabel}</span>
              </Link>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
