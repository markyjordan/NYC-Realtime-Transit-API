import * as stylex from '@stylexjs/stylex'
import { colors } from '../../styles/tokens.stylex'

export const styles = stylex.create({
  page: {
    minHeight: '100dvh',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '1rem',
    backgroundColor: colors.offWhite,
    paddingInline: '1.5rem',
  },
  message: {
    margin: 0,
    fontSize: '0.95rem',
    color: colors.textMedium,
    textAlign: 'center',
  },
})
