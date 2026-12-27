import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Navigate } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import RootLayout from './components/RootLayout/RootLayout'
import './index.css'
import ErrorPage from './routes/Error/Error'
import Documentation from './routes/Documentation/Documentation'
import GetStarted from './routes/GetStarted/GetStarted'
import Home from './routes/Home/Home'

const router = createBrowserRouter([
  {
    path: '/',
    Component: RootLayout,
    ErrorBoundary: ErrorPage,
    children: [
      {
        index: true,
        Component: Home,
      },
      {
        path: 'documentation',
        Component: Documentation,
      },
      {
        path: 'get-started',
        Component: GetStarted,
      },
      {
        path: 'auth',
        element: <Navigate to="/get-started" replace />,
      },
      {
        path: '*',
        element: <ErrorPage notFound />,
      },
    ],
  },
])

const rootElement = document.getElementById('root')

if (!rootElement) {
  throw new Error('Root element not found')
}

createRoot(rootElement).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
)
