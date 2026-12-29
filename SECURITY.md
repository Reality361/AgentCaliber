# Security policy

Review experiment and executable inputs before enabling subprocess execution. Pass only public task data. The temporary work directory separates trial files. An executable with the same user privileges may still read files outside that directory, spawn descendants, or access the network. Use a restricted OS account or container when the isolation requirements call for it.

AgentCaliber applies portable name checks, rejects links and junctions in artifact paths, bounds collected output, escapes report text, and limits inherited environment variables. The direct subprocess is terminated on timeout. Child process trees and concurrent filesystem races from an untrusted executable require external isolation. Grading answers are stored in the protocol outside the trial directory. Enforce filesystem isolation to keep them inaccessible to an adversarial agent.

Keep credentials out of commands, task inputs, collected outputs, and traces. Review any evidence before sharing. Report security issues privately to the repository owner through an available private contact channel.
