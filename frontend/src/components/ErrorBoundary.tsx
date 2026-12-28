import { Component, type ErrorInfo, type ReactNode } from 'react'
import { Button } from './ui/button'

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error(error, info.componentStack) }
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="border border-line bg-panel p-6">
        <h1 className="text-lg font-semibold">This page could not be shown</h1>
        <p className="mt-1 mb-4 text-soft">Reload to try again. Your saved data is not affected.</p>
        <Button onClick={() => window.location.reload()}>Reload</Button>
      </div>
    )
  }
}
