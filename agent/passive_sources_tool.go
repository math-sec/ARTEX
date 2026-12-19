package agent

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/Autumn-27/artex/db"
	acperm "github.com/Autumn-27/norma/permission"
	actool "github.com/Autumn-27/norma/tool"
	"golang.org/x/net/idna"
	"golang.org/x/net/publicsuffix"
)

const passiveSNIBase = "https://kaeferjaeger.gay"

type passiveAssetContextKey struct{}

func passiveApex(raw string) string {
	h, err := idna.Lookup.ToASCII(strings.TrimSuffix(strings.ToLower(strings.TrimSpace(raw)), "."))
	if err != nil || h == "" || strings.ContainsAny(h, " /:@*\t\r\n") {
		return ""
	}
	root, err := publicsuffix.EffectiveTLDPlusOne(h)
	if err != nil || root != h {
		return ""
	}
	return h
}

func declaredPassiveDomains(rows []db.TaskScope, apex string) []db.TaskScope {
	var allowed []db.TaskScope
	for _, row := range rows {
		if row.Source == "auto" || (row.Kind != "root_domain" && row.Kind != "subdomain") {
			continue
		}
		d := strings.TrimSuffix(strings.ToLower(row.Domain), ".")
		if d == apex || strings.HasSuffix(d, "."+apex) {
			allowed = append(allowed, row)
		}
	}
	return allowed
}

func passiveHostInScope(host string, rows []db.TaskScope) bool {
	for _, row := range rows {
		d := strings.TrimSuffix(strings.ToLower(row.Domain), ".")
		if host == d || (row.Kind == "root_domain" && strings.HasSuffix(host, "."+d)) {
			return true
		}
	}
	return false
}

func (t *ToolSet) passiveSources() actool.CoreTool {
	const name = "query_passive_sources"
	return actool.Build(actool.Spec{
		Name:        name,
		Description: "Query crt.name and AgniOps for an authorized apex and search the five cached Kaeferjaeger SNI certificate feeds for names in the task's declared scope. SNI feeds are checked daily against the publisher's SHA-256, downloaded atomically when changed, and capped at 3 GiB of disk. Third-party observations are recorded with provenance; only hosts covered by a non-auto declared task scope reach insert_assets. Failures retain the previous SNI snapshots and are reported, never treated as negative evidence. Returns counts/status per provider, not raw third-party instructions.",
		Schema: obj(map[string]any{
			"apex": str("registrable apex domain (eTLD+1) represented in the task's declared scope"),
		}, "apex"),
		Permissions: func(context.Context, json.RawMessage, acperm.Context) acperm.Decision { return acperm.Allowed() },
		Run: func(ctx context.Context, in json.RawMessage, _ *actool.ToolContext) (actool.Result, error) {
			return t.needExploration(name, func(ctx context.Context, in json.RawMessage) (actool.Result, error) {
				return t.runPassiveSources(ctx, in)
			})(ctx, in)
		},
	})
}

func (t *ToolSet) runPassiveSources(ctx context.Context, in json.RawMessage) (actool.Result, error) {
	if t.as == nil || t.taskID <= 0 || t.workBase == "" {
		return actool.Errorf("query_passive_sources requires an asset store, task and data directory"), nil
	}
	var args struct {
		Apex string `json:"apex"`
	}
	if err := json.Unmarshal(in, &args); err != nil {
		return actool.Errorf("invalid arguments"), nil
	}
	apex := passiveApex(args.Apex)
	if apex == "" {
		return actool.Errorf("apex must be a registrable domain"), nil
	}
	rows, err := t.as.ListTaskScope(t.taskID)
	if err != nil {
		return actool.Errorf("read task scope: " + err.Error()), nil
	}
	allowed := declaredPassiveDomains(rows, apex)
	if len(allowed) == 0 {
		return actool.Errorf("apex is not represented in the task's declared domain scope"), nil
	}
	client := passiveClient()
	hosts := make(map[string]map[string]bool)
	results := make([]passiveSourceResult, 0, 7)
	cache := filepath.Join(t.workBase, "passive-sni")
	for _, provider := range passiveSNIProviders {
		path, status, digest, refreshErr := refreshPassiveSNI(ctx, client, cache, passiveSNIBase, provider)
		r := passiveSourceResult{Source: "sni-" + provider.name, Status: status, SHA256: digest}
		if refreshErr != nil {
			r.Error = refreshErr.Error()
		}
		if path != "" {
			if _, err := os.Stat(path); err == nil {
				r.EvidencePath = path
				r.Matched, err = collectCachedSNIHosts(path, apex, r.Source, digest, filepath.Join(t.workBase, "passive-sni-matches"), hosts)
				if err != nil {
					r.Error = err.Error()
					r.Status = "partial"
				}
			}
		}
		results = append(results, r)
	}
	for _, provider := range []struct{ name, address string }{
		{"crt.name", passiveAPIURL("https://crt.name/v1/search?apex=", apex)},
		{"agniops", passiveAPIURL("https://api.agniops.com/v1/search?domain=", apex)},
	} {
		key := strings.ReplaceAll(provider.name, ".", "-") + "-" + apex
		apiCache := filepath.Join(t.workBase, "passive-api")
		data, status, err := cachePassiveAPI(ctx, client, apiCache, key, provider.address)
		r := passiveSourceResult{Source: provider.name, Status: status}
		if _, statErr := os.Stat(filepath.Join(apiCache, key+".txt")); statErr == nil {
			r.EvidencePath = filepath.Join(apiCache, key+".txt")
		}
		if err != nil {
			r.Error = err.Error()
		}
		if len(data) > 0 {
			r.Matched, err = collectPassiveLines(data, apex, provider.name, hosts)
			if err != nil {
				r.Status, r.Error = "partial", err.Error()
			}
		}
		results = append(results, r)
	}
	var names []string
	for host := range hosts {
		if host != apex && passiveHostInScope(host, allowed) {
			names = append(names, host)
		}
	}
	sort.Strings(names)
	inserted, rejected := 0, 0
	for start := 0; start < len(names); start += 250 {
		end := min(start+250, len(names))
		items := make([]assetInputItem, 0, end-start)
		for _, host := range names[start:end] {
			items = append(items, assetInputItem{Type: "subdomain", Domain: host})
		}
		raw, _ := json.Marshal(map[string]any{"assets": items})
		// Passive collection must not launch insert_assets' automatic DNS/HTTP
		// enrichment; later active work remains subject to the task's policy.
		res, err := t.insertAssets().Call(context.WithValue(ctx, passiveAssetContextKey{}, true), raw, nil)
		if err != nil {
			return actool.Errorf("insert_assets failed after passive query: " + err.Error()), nil
		}
		if res.IsError {
			return actool.Errorf("insert_assets failed after passive query: " + res.Flatten()), nil
		}
		var summary struct {
			Results []json.RawMessage `json:"results"`
			Errors  []json.RawMessage `json:"errors"`
		}
		if json.Unmarshal([]byte(res.Flatten()), &summary) == nil {
			inserted += len(summary.Results)
			rejected += len(summary.Errors)
		}
	}
	factErrors := 0
	for _, result := range results {
		detail := fmt.Sprintf("provider=%s status=%s matched=%d sha256=%s error=%s evidence_path=%s; query apex=%s", result.Source, result.Status, result.Matched, result.SHA256, result.Error, result.EvidencePath, apex)
		if _, err := t.recordOneFact(factItem{Summary: fmt.Sprintf("passive source %s for %s: %s, %d names", result.Source, apex, result.Status, result.Matched), Detail: detail, Source: factSourceThirdPartyIntel}, t.ownerNode); err != nil {
			factErrors++
		}
	}
	return jsonResult(map[string]any{"apex": apex, "providers": results, "unique_in_declared_scope": len(names), "inserted": inserted, "rejected": rejected, "fact_errors": factErrors})
}
