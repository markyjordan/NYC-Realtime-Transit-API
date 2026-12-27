import * as stylex from '@stylexjs/stylex'
import { Link } from 'react-router'
import { colors } from '../../styles/tokens.stylex'

const styles = stylex.create({
  footer: {
    backgroundColor: colors.black,
    color: 'white',
    width: '100%',
    marginTop: 'auto',
    position: 'relative',
  },
  stripe: {
    height: 5,
    width: '100%',
    backgroundImage: `linear-gradient(90deg, ${colors.subwayBlue} 0%, ${colors.subwayBlue} 33.33%, ${colors.subwayYellow} 33.33%, ${colors.subwayYellow} 66.66%, ${colors.subwayOrange} 66.66%, ${colors.subwayOrange} 100%)`,
  },
  footerContainer: {
    width: '100%',
    paddingBlock: '2.5rem 1.25rem',
    paddingInline: {
      default: '2.125rem',
      '@media (max-width: 768px)': '1.25rem',
    },
    paddingBottom: 'calc(1.25rem + env(safe-area-inset-bottom, 0px))',
  },
  footerContent: {
    display: 'grid',
    gridTemplateColumns: {
      default: '1fr 1fr',
      '@media (max-width: 768px)': '1fr',
    },
    gap: '2rem',
    marginBottom: '2rem',
  },
  footerLeftTitle: {
    color: colors.subwayYellow,
    marginBottom: '0.5rem',
    fontSize: '1.4rem',
    fontWeight: 700,
  },
  footerLeftText: {
    color: '#D6D6D2',
    lineHeight: 1.5,
    maxWidth: 340,
  },
  footerRight: {
    display: 'flex',
    justifyContent: {
      default: 'flex-end',
      '@media (max-width: 768px)': 'flex-start',
    },
    gap: {
      default: '4rem',
      '@media (max-width: 768px)': '2.5rem',
    },
    flexWrap: 'wrap',
  },
  linkGroupTitle: {
    color: 'white',
    marginBottom: '0.9rem',
    fontSize: '0.9rem',
    letterSpacing: '0.04em',
    textTransform: 'uppercase',
  },
  linkGroupLink: {
    display: 'block',
    color: '#B8B8B4',
    textDecoration: 'none',
    marginBottom: '0.55rem',
    fontSize: '0.95rem',
    transition: 'color 150ms ease',
    '@media (hover: hover) and (pointer: fine)': {
      color: {
        default: '#B8B8B4',
        ':hover': colors.subwayYellow,
      },
    },
  },
  footerBottom: {
    borderTopWidth: 1,
    borderTopStyle: 'solid',
    borderTopColor: 'rgba(255, 255, 255, 0.16)',
    paddingTop: '1.1rem',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: '1rem',
    flexWrap: 'wrap',
  },
  footerBottomText: {
    color: 'rgba(255, 255, 255, 0.72)',
    fontSize: '0.875rem',
    margin: 0,
  },
  githubLink: {
    display: 'flex',
    alignItems: 'center',
    height: '100%',
  },
  githubLogo: {
    height: 22,
    width: 'auto',
    display: 'block',
    opacity: 0.75,
    transition: 'opacity 150ms ease',
    '@media (hover: hover) and (pointer: fine)': {
      opacity: {
        default: 0.75,
        ':hover': 1,
      },
    },
  },
})

const COPYRIGHT_YEAR = new Date().getFullYear()

export default function Footer() {
  return (
    <footer {...stylex.props(styles.footer)}>
      <div {...stylex.props(styles.stripe)} aria-hidden="true" />
      <div {...stylex.props(styles.footerContainer)}>
        <div {...stylex.props(styles.footerContent)}>
          <div>
            <h3 {...stylex.props(styles.footerLeftTitle)}>NYC Realtime Transit API</h3>
            <p {...stylex.props(styles.footerLeftText)}>
              A developer-friendly REST API for exploring New York City transit data.
            </p>
          </div>

          <div {...stylex.props(styles.footerRight)}>
            <div>
              <h4 {...stylex.props(styles.linkGroupTitle)}>Explore</h4>
              <Link to="/" {...stylex.props(styles.linkGroupLink)}>
                Home
              </Link>
              <Link to="/documentation" {...stylex.props(styles.linkGroupLink)}>
                Documentation
              </Link>
              <Link to="/about" {...stylex.props(styles.linkGroupLink)}>
                About
              </Link>
            </div>

            <div>
              <h4 {...stylex.props(styles.linkGroupTitle)}>Get Started</h4>
              <Link to="/get-started" {...stylex.props(styles.linkGroupLink)}>
                Create an account
              </Link>
              <a
                href="https://github.com/markyjordan/NYC-Realtime-Transit-API"
                target="_blank"
                rel="noopener noreferrer"
                {...stylex.props(styles.linkGroupLink)}
              >
                GitHub repository
              </a>
            </div>
          </div>
        </div>

        <div {...stylex.props(styles.footerBottom)}>
          <p {...stylex.props(styles.footerBottomText)}>
            Copyright &copy; {COPYRIGHT_YEAR} NYC Realtime Transit API. This is a practice project.
          </p>
          <a
            href="https://github.com/markyjordan/NYC-Realtime-Transit-API"
            target="_blank"
            rel="noopener noreferrer"
            aria-label="NYC Realtime Transit API on GitHub"
            {...stylex.props(styles.githubLink)}
          >
            <img src="/oauth/github-white.svg" alt="" {...stylex.props(styles.githubLogo)} />
          </a>
        </div>
      </div>
    </footer>
  )
}
