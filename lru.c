#include <stdio.h>

int findLRU(int time[], int f) {
    int i, pos = 0, min = time[0];
    for(i = 1; i < f; i++)
        if(time[i] < min) {
            min = time[i];
            pos = i;
        }
    return pos;
}

int main() {
    int n, f, pages[50], frame[10], time[10];
    int i, j, k, flag1, flag2, cnt = 0, pos, faults = 0, h = 0;

    printf("Enter number of pages: ");
    scanf("%d", &n);

    printf("Enter page reference string:\n");
    for(i = 0; i < n; i++) scanf("%d", &pages[i]);

    printf("Enter number of frames: ");
    scanf("%d", &f);

    for(i = 0; i < f; i++) {
        frame[i] = -1;
        time[i] = 0;
    }

    printf("\nLRU Page Replacement:\n");

    for(i = 0; i < n; i++) {
        flag1 = flag2 = 0;

        // HIT CHECK
        for(j = 0; j < f; j++) {
            if(frame[j] == pages[i]) {
                cnt++;
                h++;                 // Hit Count
                time[j] = cnt;
                flag1 = flag2 = 1;
                break;
            }
        }

        // EMPTY FRAME
        if(flag1 == 0) {
            for(j = 0; j < f; j++)
                if(frame[j] == -1) {
                    cnt++;
                    frame[j] = pages[i];
                    time[j] = cnt;
                    faults++;
                    flag2 = 1;
                    break;
                }
        }

        // LRU REPLACEMENT
        if(flag2 == 0) {
            pos = findLRU(time, f);
            cnt++;
            frame[pos] = pages[i];
            time[pos] = cnt;
            faults++;
        }

        // PRINT FRAME STATE
        printf("Page %d -> ", pages[i]);
        for(k = 0; k < f; k++)
            printf("%d ", frame[k]);
        printf("\n");
    }

    printf("\nTotal Page Faults = %d\n", faults);
    printf("Total Page Hits = %d\n", h);
    printf("Hit Ratio = %f\n", (float)h / (float)(h + faults));

    return 0;
}
