package sandbox

import (
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"testing"
)

func TestCompactScopeDomainsPreservesEgressDecisions(t *testing.T) {
	grants := []string{
		"=login.example.test", "api.example.test", "example.test", "=only.other.test",
		"child.other.test", "*.wild.test", "x.wild.test", "separate.test",
	}
	before := slices.Clone(grants)
	compact, err := PrepareRunnerScope(grants, nil)
	if err != nil {
		t.Fatal(err)
	}
	if !slices.Equal(grants, before) {
		t.Fatal("source grants were mutated")
	}
	want := []string{"example.test", "=only.other.test", "child.other.test", "*.wild.test", "separate.test"}
	if !slices.Equal(compact, want) {
		t.Fatalf("compact = %v; want %v", compact, want)
	}
	originalPolicy, err := NewEgressPolicy("task", grants, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	compactPolicy, err := NewEgressPolicy("task", compact, nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	for _, host := range []string{
		"example.test", "api.example.test", "www.api.example.test", "login.example.test",
		"only.other.test", "child.only.other.test", "child.other.test", "sub.child.other.test",
		"wild.test", "x.wild.test", "sub.x.wild.test", "separate.test", "outside.test",
	} {
		if got, want := compactPolicy.HostInScope(host), originalPolicy.HostInScope(host); got != want {
			t.Errorf("%s: compact=%v original=%v", host, got, want)
		}
	}
}

func TestPrepareRunnerScopeLargeApprovedInventory(t *testing.T) {
	var grants []string
	for i := 0; i < 24; i++ {
		grants = append(grants, fmt.Sprintf("root-%02d.example.test", i))
	}
	for i := 0; i < 38685; i++ {
		grants = append(grants, fmt.Sprintf("host-%05d.root-%02d.example.test", i, i%24))
	}
	for i := 0; i < 7; i++ {
		grants = append(grants, fmt.Sprintf("separate-%d.other.test", i))
	}
	raw, err := json.Marshal(ExecRequest{Argv: []string{"true"}, ScopeDomains: grants})
	if err != nil {
		t.Fatal(err)
	}
	if len(raw) <= 1<<20 {
		t.Fatalf("fixture did not exceed runner body limit: %d", len(raw))
	}
	compact, err := PrepareRunnerScope(grants, nil)
	if err != nil {
		t.Fatal(err)
	}
	if len(compact) != 31 {
		t.Fatalf("retained %d grants; want 24 roots and 7 separate suffixes", len(compact))
	}
	req := ExecRequest{Argv: []string{"true"}, ScopeDomains: compact}
	if err := ValidateExecRequest(&req); err != nil {
		t.Fatal(err)
	}
	encoded, err := json.Marshal(req)
	if err != nil || len(encoded) >= 1<<20 {
		t.Fatalf("compact request bytes=%d err=%v", len(encoded), err)
	}
	t.Logf("runner request bytes: baseline=%d compact=%d; grants: baseline=%d compact=%d", len(raw), len(encoded), len(grants), len(compact))
}

func TestPrepareRunnerScopeCannotCompactDisjointGrants(t *testing.T) {
	grants := make([]string, MaxScopeEntries+1)
	for i := range grants {
		grants[i] = fmt.Sprintf("host-%d.example-%d.test", i, i)
	}
	_, err := PrepareRunnerScope(grants, nil)
	if !errors.Is(err, ErrBadRequest) || !strings.Contains(err.Error(), "exceeds runner limits") {
		t.Fatalf("want explicit bad request, got %v", err)
	}
}

func TestPrepareRunnerScopePreservesRunnerFilteringOfInvalidEntries(t *testing.T) {
	invalid := strings.Repeat("!", MaxScopeBytes)
	grants, err := PrepareRunnerScope([]string{invalid, "example.test"}, nil)
	if err != nil {
		t.Fatal(err)
	}
	req := ExecRequest{Argv: []string{"true"}, ScopeDomains: grants}
	if err := ValidateExecRequest(&req); err != nil || !slices.Equal(req.ScopeDomains, []string{"example.test"}) {
		t.Fatalf("runner filtering changed: grants=%v err=%v", req.ScopeDomains, err)
	}
}
