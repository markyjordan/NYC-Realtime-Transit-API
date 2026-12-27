import * as stylex from '@stylexjs/stylex'
import arrowDown from '../../assets/arrow-down.svg'
import nycRealtimeTransitApi from '../../assets/nyc-realtime-transit-api.svg'
import { colors } from '../../styles/tokens.stylex'

const styles = stylex.create({
  hero: {
    backgroundColor: colors.black,
    backgroundImage: `linear-gradient(140deg, ${colors.black} 0%, #121212 48%, #1C1C1C 100%)`,
    position: 'relative',
    width: '100%',
    minHeight: 'calc(100svh - 72px)',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    textAlign: 'center',
    margin: 0,
    paddingBlock: {
      default: '2.5rem 5.5rem',
      '@media (max-width: 768px)': '2rem 4.5rem',
    },
    paddingInline: '1.25rem',
    overflow: 'hidden',
  },
  heroOverlay: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundImage:
      'radial-gradient(circle at 15% 25%, rgba(20, 86, 197, 0.34) 0%, transparent 42%), radial-gradient(circle at 85% 30%, rgba(252, 204, 10, 0.14) 0%, transparent 38%), radial-gradient(circle at 55% 92%, rgba(199, 79, 11, 0.18) 0%, transparent 42%)',
    pointerEvents: 'none',
  },
  container: {
    maxWidth: 1100,
    marginBlock: 0,
    marginInline: 'auto',
    paddingInline: '0.5rem',
    width: '100%',
    position: 'relative',
    zIndex: 1,
  },
  content: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    maxWidth: 780,
    marginInline: 'auto',
  },
  logo: {
    width: '100%',
    maxWidth: 705,
    height: 'auto',
    display: 'block',
    borderRadius: 14,
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: 'rgba(255, 255, 255, 0.1)',
    boxShadow: '0 24px 70px rgba(0, 0, 0, 0.55)',
  },
  subtitle: {
    fontSize: {
      default: '1.1rem',
      '@media (max-width: 768px)': '1rem',
      '@media (max-width: 480px)': '0.95rem',
    },
    color: 'rgba(255, 255, 255, 0.82)',
    marginTop: {
      default: '1.75rem',
      '@media (max-width: 768px)': '1.35rem',
    },
    lineHeight: 1.65,
    maxWidth: 560,
    marginLeft: 'auto',
    marginRight: 'auto',
  },
  scrollIndicator: {
    position: 'absolute',
    bottom: {
      default: '1.5rem',
      '@media (max-width: 480px)': '1rem',
    },
    left: '50%',
    transform: 'translateX(-50%) scale(1)',
    zIndex: 2,
    cursor: 'pointer',
    backgroundColor: 'rgba(255, 255, 255, 0.08)',
    borderWidth: 1,
    borderStyle: 'solid',
    borderColor: 'rgba(255, 255, 255, 0.28)',
    width: 46,
    height: 46,
    borderRadius: 999,
    padding: 0,
    color: 'white',
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    transition:
      'transform 160ms cubic-bezier(0.23, 1, 0.32, 1), background-color 160ms ease, border-color 160ms ease',
    ':active': {
      transform: 'translateX(-50%) scale(0.94)',
    },
  },
  scrollIndicatorHoverable: {
    '@media (hover: hover) and (pointer: fine)': {
      backgroundColor: {
        default: 'rgba(255, 255, 255, 0.08)',
        ':hover': 'rgba(255, 255, 255, 0.16)',
      },
      borderColor: {
        default: 'rgba(255, 255, 255, 0.28)',
        ':hover': 'rgba(255, 255, 255, 0.5)',
      },
    },
  },
  scrollIcon: {
    width: 22,
    height: 22,
    display: 'block',
  },
})

export default function Hero() {
  const handleScrollDown = () => {
    document.getElementById('features-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <section {...stylex.props(styles.hero)}>
      <div {...stylex.props(styles.heroOverlay)} aria-hidden="true" />
      <div {...stylex.props(styles.container)}>
        <div {...stylex.props(styles.content)}>
          <img
            src={nycRealtimeTransitApi}
            alt="NYC Realtime Transit API"
            width={1037}
            height={173}
            {...stylex.props(styles.logo)}
          />
          <p {...stylex.props(styles.subtitle)}>
            A developer-friendly REST API for New York City subway, bus, and rail data. Clean
            endpoints, clear responses, and a simple way to start building.
          </p>
        </div>
      </div>
      <button
        type="button"
        aria-label="Scroll to next section"
        onClick={handleScrollDown}
        {...stylex.props(styles.scrollIndicator, styles.scrollIndicatorHoverable)}
      >
        <img src={arrowDown} alt="" {...stylex.props(styles.scrollIcon)} />
      </button>
    </section>
  )
}
