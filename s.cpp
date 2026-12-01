// MERGE SORT 

#include <iostream>
using namespace std;

void Merge(int Arr[], int Left, int Mid, int Right)
{
    int N1 = Mid - Left + 1;
    int N2 = Right - Mid;

    int* A = new int[N1];
    int* B = new int[N2];

    for (int I = 0; I < N1; I++)
        A[I] = Arr[Left + I];

    for (int I = 0; I < N2; I++)
        B[I] = Arr[Mid + 1 + I];

    int I = 0, J = 0, K = Left; 

    while (I < N1 && J < N2)
    {
        if (A[I] <= B[J])
            Arr[K++] = A[I++];
        else
            Arr[K++] = B[J++];
    }

    while (I < N1)
        Arr[K++] = A[I++];

    while (J < N2)
        Arr[K++] = B[J++];

    delete[] A;
    delete[] B;
}

void MergeSort(int Arr[], int Left, int Right)
{
    if (Left >= Right)
        return;

    int Mid = Left + (Right - Left) / 2;

    MergeSort(Arr, Left, Mid);
    MergeSort(Arr, Mid + 1, Right);

    Merge(Arr, Left, Mid, Right);
}

int main()
{
    int Arr[] = {38, 12, 27, 43, 9, 31, 18, 25};
    int N = sizeof(Arr) / sizeof(Arr[0]);

    MergeSort(Arr, 0, N - 1);

    for (int I = 0; I < N; I++)
        cout << Arr[I] << " ";

    return 0;
}


// QUICK SORT


#include <iostream>
using namespace std;

int Partition(int Arr[], int Low, int High)
{
    int Pivot = Arr[High];
    int I = Low - 1;

    for (int J = Low; J < High; J++)
    {
        if (Arr[J] <= Pivot)
        {
            I++;
            swap(Arr[I], Arr[J]);
        }
    }

    swap(Arr[I + 1], Arr[High]);

    return I + 1;
}

void QuickSort(int Arr[], int Low, int High)
{
    if (Low < High)
    {
        int P = Partition(Arr, Low, High);

        QuickSort(Arr, Low, P - 1);
        QuickSort(Arr, P + 1, High);
    }
}

int main()
{
    int Arr[] = {7, 2, 9, 4, 3, 8, 1};
    int N = sizeof(Arr) / sizeof(Arr[0]);

    QuickSort(Arr, 0, N - 1);

    for (int I = 0; I < N; I++)
        cout << Arr[I] << " ";

    return 0;
}


// BUCKET SORT , THIS CODE IS LIMITED FOR RANGE 0 - 49


#include <iostream>
using namespace std;

void BucketSort(int Arr[], int N)
{
    int Buckets[5][N];
    int Count[5] = {0};

    for (int I = 0; I < N; I++)
    {
        int Index = Arr[I] / 10;
        Buckets[Index][Count[Index]] = Arr[I];
        Count[Index]++;
    }

    for (int I = 0; I < 5; I++)
    {
        for (int J = 0; J < Count[I] - 1; J++)
        {
            for (int K = 0; K < Count[I] - J - 1; K++)
            {
                if (Buckets[I][K] > Buckets[I][K + 1])
                {
                    int Temp = Buckets[I][K];
                    Buckets[I][K] = Buckets[I][K + 1];
                    Buckets[I][K + 1] = Temp;
                }
            }
        }
    }

    int K = 0;

    for (int I = 0; I < 5; I++)
    {
        for (int J = 0; J < Count[I]; J++)
        {
            Arr[K] = Buckets[I][J];
            K++;
        }
    }
}

int main()
{
    int Arr[] = {29, 25, 3, 49, 9, 37, 21, 43};
    int N = sizeof(Arr) / sizeof(Arr[0]);

    BucketSort(Arr, N);

    for (int I = 0; I < N; I++)
        cout << Arr[I] << " ";

    return 0;
}


// RADIX SORT 


#include <iostream>
using namespace std;

const int MAXN = 1000;

int GetMax(int Arr[], int N)
{
    int Max = Arr[0];

    for (int I = 1; I < N; I++)
    {
        if (Arr[I] > Max)
            Max = Arr[I];
    }

    return Max;
}

void RadixSort(int Arr[], int N)
{
    if (N <= 1)
        return;

    int Max = GetMax(Arr, N);

    for (int Place = 1; Max / Place > 0; Place *= 10)
    {
        int Buckets[10][MAXN];
        int Count[10] = {0};

        for (int I = 0; I < N; I++)
        {
            int Digit = (Arr[I] / Place) % 10;

            Buckets[Digit][Count[Digit]] = Arr[I];
            Count[Digit]++;
        }

        int K = 0;

        for (int I = 0; I < 10; I++)
        {
            for (int J = 0; J < Count[I]; J++)
            {
                Arr[K] = Buckets[I][J];
                K++;
            }
        }
    }
}

int main()
{
    int Arr[] = {170, 45, 75, 90, 802, 24, 2, 66};
    int N = sizeof(Arr) / sizeof(Arr[0]);

    RadixSort(Arr, N);

    for (int I = 0; I < N; I++)
        cout << Arr[I] << " ";

    return 0;
}


// RADIX WITH COUNT SORT

