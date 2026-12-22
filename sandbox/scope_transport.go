package sandbox

import (
	"fmt"
	"strings"
)

// CompactScopeDomains removes only grants already covered by another approved
// suffix grant. It preserves the order and spelling of every remaining entry;
// the task's stored scope and evidence are never changed. Exact-host grants
// cannot cover children, while a suffix grant covers itself and its children.
func CompactScopeDomains(domains []string) []string {
	if len(domains) == 0 {
		return domains
	}
	suffixes := make(map[string]struct{}, len(domains))
	for _, raw := range domains {
		if key, exact, ok := scopeTransportKey(raw); ok && !exact {
			suffixes[key] = struct{}{}
		}
	}
	kept := make([]string, 0, len(domains))
	for _, raw := range domains {
		key, exact, ok := scopeTransportKey(raw)
		if !ok {
			kept = append(kept, raw) // Let the runner reject or drop invalid entries as before.
			continue
		}
		covered := false
		for part := key; part != ""; {
			if exact || part != key {
				if _, found := suffixes[part]; found {
					covered = true
					break
				}
			}
			dot := strings.IndexByte(part, '.')
			if dot < 0 {
				break
			}
			part = part[dot+1:]
		}
		if !covered {
			kept = append(kept, raw)
		}
	}
	return kept
}

func scopeTransportKey(raw string) (string, bool, bool) {
	if _, ok := canonScopeDomain(raw); !ok {
		return "", false, false
	}
	exact := strings.HasPrefix(raw, "=")
	key := strings.TrimPrefix(raw, "=")
	key = strings.TrimPrefix(key, "*.")
	key = strings.ToLower(strings.TrimSuffix(key, "."))
	return key, exact, true
}

// PrepareRunnerScope checks the runner's per-list limits before a network
// request. An irreducibly large approved scope is an explicit policy error,
// never a transport outage that pauses the task.
func PrepareRunnerScope(domains, cidrs []string) ([]string, error) {
	compact := CompactScopeDomains(domains)
	validDomains, _ := filterScope(compact, canonScopeDomain)
	validCIDRs, _ := filterScope(cidrs, canonScopeCIDR)
	if len(compact) > MaxScopeEntries || len(cidrs) > MaxScopeEntries ||
		joinedLen(validDomains) > MaxScopeBytes || joinedLen(validCIDRs) > MaxScopeBytes {
		return nil, fmt.Errorf("%w: approved scope exceeds runner limits after compaction (%d domains, %d CIDRs); narrow the approved scope or split the task", ErrBadRequest, len(compact), len(cidrs))
	}
	return compact, nil
}
