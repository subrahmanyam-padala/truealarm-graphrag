import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './app/App'
import '@fontsource-variable/inter/index.css'
import './styles.css'
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, staleTime: 15000, gcTime: 300000, refetchOnWindowFocus: false },
    mutations: { retry: false },
  },
})
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
)
