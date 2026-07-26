"""
main.py — Entry point for Nova Voice Assistant.

Run with:
    python main.py
"""

from orchestrator import VoiceOrchestrator

if __name__ == "__main__":
    print("🤖 Nova Voice Assistant starting...")
    print("Say 'Hey Nova' followed by your command")
    VoiceOrchestrator().run()
