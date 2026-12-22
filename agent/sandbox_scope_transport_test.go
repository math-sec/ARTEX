package agent

import (
	"errors"
	"fmt"
	"testing"

	"github.com/Autumn-27/artex/sandbox"
)

func TestExecInSandboxCompactsTransportScope(t *testing.T) {
	runner := &denyCaptureRunner{}
	paused := false
	SetSandboxExecutor(&SandboxExecutor{Mode: sandbox.ModeRequired, Runner: runner, OnUnavailable: func(string, error) { paused = true }})
	t.Cleanup(func() { SetSandboxExecutor(nil) })
	grants := []string{"example.test", "api.example.test", "=only.other.test"}
	ctx := WithSandboxRunInfo(t.Context(), SandboxRunInfo{TaskID: "scope-transport", ScopeDomains: grants})
	if _, err := ExecInSandbox(ctx, []string{"true"}, "", 1000, nil); err != nil {
		t.Fatal(err)
	}
	if len(runner.req.ScopeDomains) != 2 || runner.req.ScopeDomains[0] != "example.test" || runner.req.ScopeDomains[1] != "=only.other.test" {
		t.Fatalf("runner received %v", runner.req.ScopeDomains)
	}
	if len(grants) != 3 || paused {
		t.Fatalf("source scope changed or task paused: grants=%v paused=%v", grants, paused)
	}

	tooLarge := make([]string, sandbox.MaxScopeEntries+1)
	for i := range tooLarge {
		tooLarge[i] = fmt.Sprintf("host-%d.example-%d.test", i, i)
	}
	runner.req = sandbox.ExecRequest{}
	ctx = WithSandboxRunInfo(t.Context(), SandboxRunInfo{TaskID: "scope-transport", ScopeDomains: tooLarge})
	_, err := ExecInSandbox(ctx, []string{"true"}, "", 1000, nil)
	if !errors.Is(err, sandbox.ErrBadRequest) || runner.req.Argv != nil || paused {
		t.Fatalf("oversize request err=%v sent=%v paused=%v", err, runner.req.Argv, paused)
	}
}
