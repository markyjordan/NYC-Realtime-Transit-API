import { useUser } from '@clerk/react'

export function useAccountLabel(fallback = 'Get Started') {
  const { user } = useUser()

  if (!user) {
    return fallback
  }

  const firstName = user.firstName?.trim()

  return firstName || user.primaryEmailAddress?.emailAddress || fallback
}
