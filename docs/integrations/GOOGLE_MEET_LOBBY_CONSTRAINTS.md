# Google Meet Lobby Integration Constraints

## Confirmed platform behavior
- Google Meet's documented REST API exposes spaces, members, conference records, participants, participant sessions, and artifacts. The published API surface does not document a method to list or approve live waiting-room join requests.
- The documented manual workflow is to inspect the waiting-room queue and admit participants individually (or use Admit all). Waiting-room chat is one-way from the main room to waiting participants.
- Admission authority depends on the meeting/account type. For personal Google accounts, only the meeting creator can admit. For Workspace meetings, only a participant from the organizer's organization can admit an uninvited person who is outside that organization. Workspace host/co-host permissions and meeting access settings also affect the flow.
- Anonymous users or third-party bots using Ask to join can be automatically denied in some meeting configurations.

## Engineering consequence
The current Google Meet integration cannot honestly be implemented using the documented Meet REST API alone. It requires a supported host/co-host browser session and an explicitly authorized UI automation adapter, or a platform-supported integration that exposes waiting-room moderation.

## Required preflight before enabling lobby automation
1. Confirm meeting platform and meeting type.
2. Confirm Quantum-AI's browser identity is the organizer or has the required host/co-host authority.
3. Confirm the host controls expose the waiting-room queue and the Admit action to that identity.
4. Confirm the user explicitly delegated this exact meeting and approved lobby moderation.
5. If the queue or Admit action is unavailable, stop and hand over to the founder; never silently bypass access controls.

## No false readiness claims
The policy engine and tests do not mean the bot can currently see the live lobby, ask the main-room participant, click Admit, or verify that the guest entered. Browser UI integration and a real host-account test remain outstanding.
