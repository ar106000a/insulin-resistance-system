import { Component, type ErrorInfo, type ReactNode } from 'react'

interface State { error: Error | null }

export default class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('UI error', error, info.componentStack)
  }

  render() {
    if (!this.state.error) return this.props.children
    const chunkFailed = /Loading chunk|dynamically imported module/i.test(this.state.error.message)
    return (
      <div className="page">
        <div className="surface empty" role="alert">
          <h2>{chunkFailed ? 'A new version is available' : 'This page could not be shown'}</h2>
          <p>
            {chunkFailed ? 'Reload to get the latest version of IR Detect.'
              : 'Something in this page failed to load. Your saved data is not affected.'}
          </p>
          <button className="btn" onClick={() => window.location.reload()}>Reload page</button>
        </div>
      </div>
    )
  }
}
