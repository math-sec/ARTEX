package agent

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/Autumn-27/artex/db"
)

func TestPassiveSNIRefreshHashAndStaleSnapshot(t *testing.T) {
	provider := passiveSNIProvider{name: "amazon", path: "sni-ip-ranges/amazon/ipv4_merged_sni.txt"}
	body := "1.2.3.4:443 -- [api.example.com *.example.com other.net]\n"
	wrongHash := false
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Query().Get("info") != "" {
			digest := sha256.Sum256([]byte(body))
			if wrongHash {
				digest = sha256.Sum256([]byte("wrong"))
			}
			fmt.Fprintf(w, `{"hashes":{"sha256":%q}}`, hex.EncodeToString(digest[:]))
			return
		}
		if r.URL.Path != "/"+provider.path {
			http.NotFound(w, r)
			return
		}
		fmt.Fprint(w, body)
	}))
	defer server.Close()
	cache := t.TempDir()
	client := server.Client()
	path, status, remoteDigest, err := refreshPassiveSNI(context.Background(), client, cache, server.URL, provider)
	if err != nil || status != "updated" {
		t.Fatalf("first refresh: %s, %v", status, err)
	}
	hosts := make(map[string]map[string]bool)
	count, err := collectSNIHosts(path, "example.com", hosts, "sni-amazon")
	if err != nil || count != 1 || hosts["other.net"] != nil {
		t.Fatalf("parsed hosts=%v count=%d err=%v", hosts, count, err)
	}
	matchedCache := filepath.Join(cache, "matches")
	hosts = make(map[string]map[string]bool)
	count, err = collectCachedSNIHosts(path, "example.com", "sni-amazon", remoteDigest, matchedCache, hosts)
	if err != nil || count != 1 {
		t.Fatalf("first apex cache: %d %v", count, err)
	}
	if err := os.Remove(path + ".checked"); err != nil {
		t.Fatal(err)
	}
	_, status, _, err = refreshPassiveSNI(context.Background(), client, cache, server.URL, provider)
	if err != nil || status != "unchanged" {
		t.Fatalf("same hash: %s, %v", status, err)
	}
	body = "5.6.7.8:443 -- [new.example.com]\n"
	wrongHash = true
	if err := os.Remove(path + ".checked"); err != nil {
		t.Fatal(err)
	}
	_, status, _, err = refreshPassiveSNI(context.Background(), client, cache, server.URL, provider)
	if err == nil || status != "stale" {
		t.Fatalf("mismatch: %s, %v", status, err)
	}
	data, err := os.ReadFile(filepath.Join(cache, "amazon.txt"))
	if err != nil || !strings.Contains(string(data), "api.example.com") {
		t.Fatalf("previous snapshot was lost: %q %v", data, err)
	}
}

func TestPassiveHostNormalizationBoundary(t *testing.T) {
	for raw, want := range map[string]string{
		"API.Example.COM.":  "api.example.com",
		"*.example.com":     "",
		"badexample.com":    "",
		"api.other.net":     "",
		"api.example.com@x": "",
	} {
		if got := normalizePassiveHost(raw, "example.com"); got != want {
			t.Errorf("normalizePassiveHost(%q)=%q, want %q", raw, got, want)
		}
	}
}

func TestPassiveDeclaredScopeDoesNotWidenFromObservedApex(t *testing.T) {
	rows := []db.TaskScope{
		{Kind: "subdomain", Domain: "api.example.com", Source: "manual"},
		{Kind: "root_domain", Domain: "example.com", Source: "auto"},
		{Kind: "root_domain", Domain: "other.net", Source: "manual"},
	}
	allowed := declaredPassiveDomains(rows, "example.com")
	if len(allowed) != 1 || !passiveHostInScope("api.example.com", allowed) || passiveHostInScope("admin.example.com", allowed) {
		t.Fatalf("declared passive scope widened: %+v", allowed)
	}
	if got := passiveApex("api.example.com"); got != "" {
		t.Fatalf("subdomain accepted as registrable apex: %q", got)
	}
}

func TestPassiveAPICacheKeepsStaleDataOnProviderFailure(t *testing.T) {
	fail := false
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		if fail {
			http.Error(w, "unavailable", http.StatusTooManyRequests)
			return
		}
		fmt.Fprint(w, "api.example.com\n")
	}))
	defer server.Close()
	dir := t.TempDir()
	data, status, err := cachePassiveAPI(context.Background(), server.Client(), dir, "crt-example.com", server.URL)
	if err != nil || status != "updated" || string(data) != "api.example.com\n" {
		t.Fatalf("first query: %q %s %v", data, status, err)
	}
	path := filepath.Join(dir, "crt-example.com.txt")
	old := time.Now().Add(-25 * time.Hour)
	if err := os.Chtimes(path, old, old); err != nil {
		t.Fatal(err)
	}
	fail = true
	data, status, err = cachePassiveAPI(context.Background(), server.Client(), dir, "crt-example.com", server.URL)
	if err == nil || status != "stale" || string(data) != "api.example.com\n" {
		t.Fatalf("stale query: %q %s %v", data, status, err)
	}
}
