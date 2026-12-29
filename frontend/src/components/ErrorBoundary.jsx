import { Component } from "react";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null, info: null };
  }

  componentDidCatch(error, info) {
    console.error("💥 CRASH:", error, info);
    this.setState({ error, info });
  }

  render() {
    if (this.state.error) {
      return (
        <div style={{ padding: 40, fontFamily: "monospace" }}>
          <h1 style={{ color: "crimson" }}>💥 App Crashed</h1>
          <p style={{ color: "#555" }}>Yeh error detail hai — fix karne ke liye:</p>
          <pre
            style={{
              background: "#f5f5f5",
              padding: 16,
              borderRadius: 8,
              overflow: "auto",
              whiteSpace: "pre-wrap",
              fontSize: 13,
            }}
          >
            {this.state.error.toString()}
            {"\n\n"}
            {this.state.info?.componentStack}
          </pre>
        </div>
      );
    }
    return this.props.children;
  }
}