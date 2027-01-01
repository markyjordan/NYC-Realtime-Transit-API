import { useUser } from '@clerk/react'

type ClerkUser = ReturnType<typeof useUser>['user']

export function getAccountLabel(user: ClerkUser, fallback = 'Get Started') {
  if (!user) {
    return fallback
  }

  const firstName = user.firstName?.trim()

  return firstName || user.primaryEmailAddress?.emailAddress || fallback
}

export function useAccountLabel(fallback = 'Get Started') {
  const { user } = useUser()
  return getAccountLabel(user, fallback)
}
